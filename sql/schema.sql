CREATE TABLE books (
    book_id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    subtitle TEXT,
    description TEXT,
    release_date DATE,
    date_precision TEXT NOT NULL,
    page_count INTEGER,
    cover_url TEXT,
    isbn_13 TEXT
);


CREATE TABLE genres (
    genre_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE book_genres (
    book_id INTEGER NOT NULL,
    genre_id INTEGER NOT NULL,
    PRIMARY KEY (book_id, genre_id),
    FOREIGN KEY (book_id) REFERENCES books(book_id),
    FOREIGN KEY (genre_id) REFERENCES genres(genre_id)
);

CREATE TABLE authors (
    author_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL 
);

CREATE TABLE book_authors (
    book_id INTEGER NOT NULL,
    author_id INTEGER NOT NULL,
    PRIMARY KEY (book_id, author_id),
    FOREIGN KEY (book_id) REFERENCES books(book_id),
    FOREIGN KEY (author_id) REFERENCES authors(author_id)
);


CREATE TABLE daily_ratings (
    book_id INTEGER NOT NULL,
    snapshot_date DATE NOT NULL,
    rating DOUBLE,
    ratings_count INTEGER,
    users_count INTEGER,
    PRIMARY KEY (book_id, snapshot_date),
    FOREIGN KEY (book_id) REFERENCES books(book_id)
);