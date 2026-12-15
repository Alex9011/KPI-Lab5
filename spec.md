# Лабораторна робота №5. Архітектура

## Мета

Побудувати компонентну модель бібліотечної системи на основі ЛР1-ЛР4.

## Архітектура

Обрав шарову архітектуру з одним Backend та однією LibraryDB. До системи входять UI, API, AccessGuard, сервіси, Data Access та БД.

Identity Provider знаходиться за межами системи, перевіряє сесію та надає інформацію про роль. AccessGuard відповідає за права доступу. Оплати та розсилки не додаються, бо таких вимог не було.

У ЛР3 LoanService звертався напряму до БД. У ЛР5 додано Data Access для відокремлення бізнес-логіки від роботи з даними. LoanController залишено обробником видачі у складі Library API.

## Інтерфейси

| Інтерфейс | Надає | Використовує | Призначення |
|---|---|---|---|
| IUserUI | UI | Користувачі | Каталог та форми |
| ILibraryAPI | API | UI | Обробка запитів |
| IAuthorization | AccessGuard | API | Перевірка прав |
| ICatalog | CatalogService | API | Робота з каталогом |
| IMembers | MemberService | API | Робота з читачами |
| ILoans | LoanService | API | Видача та повернення |
| ILibraryData | Data Access | CatalogService, MemberService, LoanService | Робота з даними |
| IStorage | LibraryDB | Data Access | Зберігання даних |
| IIdentity | Identity Provider | AccessGuard | Перевірка сесії |

## Прецеденти

- CatalogService: UC-01, UC-02, UC-09, UC-10.
- MemberService: UC-03, UC-04.
- LoanService: UC-05, UC-06, UC-07, UC-08.

UC-01 та UC-02 доступні без авторизації. Решта операцій потребують відповідної ролі працівника.

## Видача примірника

AccessGuard перевіряє права. LoanService перевіряє наявність Member та Copy. При відсутності прав повертається 403, при відсутності даних - 404.

Після початку транзакції виконується lockCopy та перевіряється dueAt > borrowedAt. Доступність визначається відсутністю Loan з returned_at = NULL. При помилці строку повертається 422, при зайнятому Copy - 409. В обох випадках виконується rollbackTx.

При успішній видачі створюється нова Loan з UUID. Після commit API повертає 201, а UI показує loanId, copyId, dueAt та оновлює доступність через getAvailability.

Кожен запит має власну транзакцію tx. При одночасній видачі одного Copy лише один запит може завершитися успішно.

## Узгодженість

Збережено Book, Author, Copy, Member та Loan з ЛР1. Поля Copy.available немає. Повторна видача не змінює історію, а при поверненні виконується returned_at >= borrowed_at.

Порядок виконання транзакції відповідає ЛР4.

## Критерії прийнятності

- Backend складається з трьох шарів.
- D04 проходить через HTTP in, D13 через Identity out.
- ILibraryAPI та IIdentity показані як provided-інтерфейси.
- D09, D10, D11 ведуть до Data Access, D12 до LibraryDB.
- Усі D01-D13 мають трасування до ЛР1-ЛР4.
- Покрито UC-01 - UC-10, FR-01 - FR-16, S-01 - S-08.
- Видача виконується в одній транзакції.
- Передавання даних захищено TLS 1.2+ відповідно до NFR-03.

## Результат

- [Діаграма](component.puml)
- [SVG](render/component.svg)
- [PNG](render/component.png)
- [Аудит](ai/audit.md)