import sqlite3

DB_NAME = 'motorpro.db'


def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn


def init_db():
    conn = get_db()
    conn.executescript('''
    CREATE TABLE IF NOT EXISTS brands (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        country TEXT NOT NULL,
        premium INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS clients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        full_name TEXT NOT NULL,
        phone TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        car_number TEXT NOT NULL UNIQUE
    );
    CREATE TABLE IF NOT EXISTS repairs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        brand_id INTEGER NOT NULL,
        client_id INTEGER,
        price REAL NOT NULL,
        days INTEGER NOT NULL,
        start_date TEXT NOT NULL,
        FOREIGN KEY (brand_id) REFERENCES brands(id),
        FOREIGN KEY (client_id) REFERENCES clients(id)
    );
    ''')
    count = conn.execute('SELECT COUNT(*) FROM brands').fetchone()[0]
    if count == 0:
        conn.executemany(
            'INSERT INTO brands (name, country, premium) VALUES (?, ?, ?)',
            [('Toyota', 'Япония', 0), ('BMW', 'Германия', 1),
             ('Lada', 'Россия', 0), ('Kia', 'Южная Корея', 0)])
        conn.executemany(
            'INSERT INTO clients (full_name, phone, email, car_number) VALUES (?, ?, ?, ?)',
            [('Иванов Иван Иванович', '+79001112233', 'ivanov@mail.ru', 'А123ВС46'),
             ('Петрова Анна Сергеевна', '+79004445566', 'petrova@mail.ru', 'В456ОР46'),
             ('Сидоров Пётр Алексеевич', '+79007778899', 'sidorov@mail.ru', 'К789МН46')])
        conn.executemany(
            'INSERT INTO repairs (title, brand_id, client_id, price, days, start_date) VALUES (?, ?, ?, ?, ?, ?)',
            [('Замена масла', 1, 1, 4500, 1, '2027-01-10'),
             ('Замена тормозных колодок', 2, 2, 12000, 2, '2027-01-12'),
             ('Диагностика подвески', 3, None, 3000, 1, '2027-01-15'),
             ('Ремонт двигателя', 4, 3, 65000, 7, '2027-01-20')])
    conn.commit()
    conn.close()
