import pandas as pd
from etl_pipeline import transform

def test_normal():
    df = pd.DataFrame({
        'email': ['a@test.com'],
        'name.first': ['John'],
        'name.last': ['Doe'],
        'dob.age': [25],
        'dob.date': ['2000-01-01'],
        'nat': ['US'],
        'gender': ['male']
    })

    result = transform(df)
    assert result['age_group'][0] == 'Young Adult'
    assert result['email_domain'][0] == 'test.com'


def test_duplicates():
    df = pd.DataFrame({
        'email': ['a@test.com', 'a@test.com']
    })

    result = transform(df)
    assert len(result) == 1


def test_missing_email():
    df = pd.DataFrame({
        'email': [None]
    })

    result = transform(df)
    assert result.empty


def test_empty():
    df = pd.DataFrame()
    result = transform(df)
    assert result.empty