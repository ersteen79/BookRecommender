INSERT OR REPLACE INTO books (book_id, title, subtitle, description, release_date, date_precision, page_count, cover_url, isbn_13)
SELECT
    book_id,
    title,
    subtitle,
    description,
    release_date,
    date_precision,
    pages,
    cover_url,
    isbn_13
FROM 'data/clean/books.parquet';