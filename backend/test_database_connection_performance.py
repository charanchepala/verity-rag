
from time import perf_counter

print("=" * 75)
print("DATABASE CONNECTION PERFORMANCE DIAGNOSTICS")
print("=" * 75)


start = perf_counter()

import psycopg

print(
    f"\nPsycopg import: "
    f"{perf_counter() - start:.4f} seconds",
    flush=True
)


start = perf_counter()

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from app.core.config import settings

print(
    f"SQLAlchemy and settings import: "
    f"{perf_counter() - start:.4f} seconds",
    flush=True
)


database_url = make_url(settings.DATABASE_URL)


print("\nDATABASE CONFIGURATION:")
print("Driver:", database_url.drivername)
print("Host:", database_url.host)
print("Port:", database_url.port)
print("Database:", database_url.database)


def test_direct_connection(host: str):

    print(f"\nTesting direct Psycopg connection: {host}")
    print("Connecting...", flush=True)

    start = perf_counter()

    try:
        with psycopg.connect(
            host=host,
            port=database_url.port or 5432,
            dbname=database_url.database,
            user=database_url.username,
            password=database_url.password,
            connect_timeout=10
        ) as connection:

            connection_time = perf_counter() - start

            print(
                f"Connection time: "
                f"{connection_time:.4f} seconds",
                flush=True
            )

            query_start = perf_counter()

            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                result = cursor.fetchone()

            print(
                f"Query time: "
                f"{perf_counter() - query_start:.4f} seconds"
            )

            print("Query result:", result)
            print("Status: PASSED")

    except Exception as error:

        print("Status: FAILED")
        print("Error type:", type(error).__name__)
        print(
            f"Elapsed time: "
            f"{perf_counter() - start:.4f} seconds"
        )


def test_sqlalchemy_connection(host: str):

    print(f"\nTesting SQLAlchemy connection: {host}")

    test_url = database_url.set(host=host)

    start = perf_counter()

    engine = create_engine(
        test_url,
        pool_pre_ping=True,
        connect_args={
            "connect_timeout": 10
        }
    )

    print(
        f"Engine creation: "
        f"{perf_counter() - start:.4f} seconds"
    )

    try:

        start = perf_counter()

        with engine.connect() as connection:

            print(
                f"First connection: "
                f"{perf_counter() - start:.4f} seconds",
                flush=True
            )

            query_start = perf_counter()

            result = connection.execute(
                text("SELECT 1")
            ).scalar()

            print(
                f"First query: "
                f"{perf_counter() - query_start:.4f} seconds"
            )

            print("Query result:", result)

        start = perf_counter()

        with engine.connect() as connection:

            result = connection.execute(
                text("SELECT 1")
            ).scalar()

        print(
            f"Pooled connection and query: "
            f"{perf_counter() - start:.4f} seconds"
        )

        print("Status: PASSED")

    except Exception as error:

        print("Status: FAILED")
        print("Error type:", type(error).__name__)

    finally:
        engine.dispose()


print("\n" + "=" * 75)
print("DIRECT DRIVER CONNECTION TESTS")
print("=" * 75)

test_direct_connection("localhost")
test_direct_connection("127.0.0.1")


print("\n" + "=" * 75)
print("SQLALCHEMY CONNECTION TESTS")
print("=" * 75)

test_sqlalchemy_connection("localhost")
test_sqlalchemy_connection("127.0.0.1")


print("\n" + "=" * 75)
print("Database connection diagnostics completed.")
print("=" * 75)
