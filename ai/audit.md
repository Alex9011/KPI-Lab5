# Аудит ЛР5

## Топ-3 розбіжності

### 1. Перевірка сесії

У ЛР2 не було визначено спосіб перевірки сесії, а у ЛР3 за це відповідав AccessGuard. Уточнено відповідальність Identity Provider та AccessGuard. Додано порти для зовнішньої взаємодії.
Таким чином AccessGuard відповідає за доступ до операцій бібліотеки, а Identity Provider за перевірку сесії.

**Коміт моделі:** `e86a796c6260657a37f8ff13670e1221e4f3291d`

Додаткове уточнення: `d923131`.


### 2. Доступ до бази даних

У ЛР3 LoanService звертався безпосередньо до LibraryDB. У ЛР5 між ними додано Data Access. LoanService керує транзакцією, а Data Access виконує операції з БД.
LoanService відповідає за порядок виконання операцій, а Data Access працює з БД у межах однієї транзакції.

**Коміт моделі:** `bbbde2c380ee769846810677befe6e02d1131508`

Додаткове уточнення операцій: `c54ab27`.


### 3. Назва API та структура Backend

LoanController відповідав за видачу, хоча API в ЛР5 використовується для всіх UC. Назву змінено на Library API. Backend розділено на три шари.
Назва Library API краще відображає призначення компонента, оскільки він працює не тільки з видачею примірників.

**Коміт моделі:** `8e2fa50269651d66843f7883a4a1e151b48d9ed9`

## Додаткове виправлення

Відповідно до NFR-03 з ЛР2 додано вимогу використання HTTPS та TLS 1.2+.

Коміт: `34386c0`.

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
