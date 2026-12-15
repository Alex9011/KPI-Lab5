# Аудит ЛР5

## Топ-3 розбіжності

### 1. Перевірка сесії

У ЛР2 не було визначено спосіб перевірки сесії, а у ЛР3 за це відповідав AccessGuard. Уточнено відповідальність Identity Provider та AccessGuard. Додано порти для зовнішньої взаємодії.
Таким чином AccessGuard відповідає за доступ до операцій бібліотеки, а Identity Provider за перевірку сесії.

**Коміт моделі:** `905c81b62e93607f5be8fa81e5846fc85bd02129`

Додаткове уточнення: `215958b`.


### 2. Доступ до бази даних

У ЛР3 LoanService звертався безпосередньо до LibraryDB. У ЛР5 між ними додано Data Access. LoanService керує транзакцією, а Data Access виконує операції з БД.
LoanService відповідає за порядок виконання операцій, а Data Access працює з БД у межах однієї транзакції.

**Коміт моделі:** `8feadb9577c2fbf7ca757667ae1594f14fce37ed`

Додаткове уточнення операцій: `f88f40b`.


### 3. Назва API та структура Backend

LoanController відповідав за видачу, хоча API в ЛР5 використовується для всіх UC. Назву змінено на Library API. Backend розділено на три шари.
Назва Library API краще відображає призначення компонента, оскільки він працює не тільки з видачею примірників.

**Коміт моделі:** `2dce2bc820177d88cc0ded5b4f682b953f7c590f`

## Додаткове виправлення

Відповідно до NFR-03 з ЛР2 додано вимогу використання HTTPS та TLS 1.2+.

Коміт: `96216dd`.

## Трасування залежностей

| ID | Хто використовує | Хто надає | Джерело |
|---|---|---|---|
| D01 | Reader → IUserUI | UI | ЛР2, UC-01, UC-02 |
| D02 | Librarian → IUserUI | UI | ЛР2, UC-01 - UC-08; ЛР3, S-01 |
| D03 | Cataloger → IUserUI | UI | ЛР2, UC-01, UC-02, UC-09, UC-10 |
| D04 | UI → ILibraryAPI | API | ЛР3, submitLoan; ЛР4, прийняття запиту |
| D05 | API → IAuthorization | AccessGuard | ЛР2, FR-01, FR-15; ЛР3, authorize |
| D06 | API → ICatalog | CatalogService | ЛР2, UC-01, UC-02, UC-09, UC-10 |
| D07 | API → IMembers | MemberService | ЛР2, UC-03, UC-04 |
| D08 | API → ILoans | LoanService | ЛР2, UC-05 - UC-08; ЛР3, issueLoan |
| D09 | CatalogService → ILibraryData | DataAccess | ЛР1, Book, Author, Copy, Loan; ЛР2, UC-02 |
| D10 | MemberService → ILibraryData | DataAccess | ЛР1, Member; ЛР2, UC-03, UC-04 |
| D11 | LoanService → ILibraryData | DataAccess | ЛР3, S-01, S-07; ЛР4, транзакція видачі |
| D12 | DataAccess → IStorage | LibraryDB | ЛР1, C1-C5; ЛР4, операції з БД |
| D13 | AccessGuard → IIdentity | IdentityProvider | ЛР2, FR-01, FR-15; ЛР3, S-08; зовнішня інтеграція обрана в ЛР5 |

## Трасування компонентів

| Компонент | Зв'язок з попередніми роботами |
|---|---|
| UI | ЛР2, усі UC; ЛР3, форма видачі |
| Library API | ЛР3, LoanController та submitLoan |
| AccessGuard | ЛР2, FR-01, FR-15; ЛР3, authorize |
| CatalogService | ЛР1, Book, Author, Copy; ЛР2, UC-01, UC-02, UC-09, UC-10 |
| MemberService | ЛР1, Member; ЛР2, UC-03, UC-04 |
| LoanService | ЛР1, Loan; ЛР2, UC-05, UC-06, UC-07, UC-08 |
| Data Access | ЛР3, операції з БД; ЛР4, транзакція |
| LibraryDB | ЛР1, ER-модель; ЛР3, LibraryDB |
| Identity Provider | ЛР2, вимоги до сесії; рішення ЛР5 |

## Трасування сценаріїв

| Сценарій | Вимоги | Компоненти та результат |
|---|---|---|
| S-01 | FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08 | LoanService створює Loan |
| S-02 | FR-13 | LoanService створює нову Loan без зміни історії |
| S-03 | FR-04, FR-09, FR-12 | LoanService повертає відмову 409 |
| S-04 | FR-05, FR-09, FR-16 | LoanService повертає відмову 422 |
| S-05 | FR-02, FR-09, FR-10 | Data Access не знаходить Member |
| S-06 | FR-03, FR-09, FR-11 | Data Access не знаходить Copy |
| S-07 | FR-14 | Data Access та LibraryDB блокують Copy |
| S-08 | FR-01, FR-09, FR-15 | AccessGuard відхиляє запит |

У ЛР5 залишив сутності та правила з ЛР1 і ЛР2. Взаємодію компонентів побудовано на ЛР3, а порядок виконання транзакції взято з ЛР4.
