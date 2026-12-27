import os 
import psycopg
import pytest

@pytest.fixture
def conn():
    connection = psycopg.connect(os.environ["DATABASE_URL"])
    yield connection
    connection.rollback()
    connection.close()