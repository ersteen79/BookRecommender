# BookRecommender

BookRecommender is a phone-friendly web app, now in development, that helps readers discover new and upcoming books. It will show releases from the last 30 days and the next 30, recommend books based on genre, length, rating, popularity and mood, and link to Bookshop.org to buy. Behind it, a Python and SQL data pipeline will collect book data every night from the Hardcover and Google Books APIs, clean it into one record per book, and prepare it for the app. I'm building it on my own computer first, then moving it to AWS.


## Database Tables
```mermaid
erDiagram
    books ||--o{ book_genres : has
    genres ||--o{ book_genres : has
    books ||--o{ book_authors : has
    authors ||--o{ book_authors : has
    books ||--o{ daily_ratings : has
```