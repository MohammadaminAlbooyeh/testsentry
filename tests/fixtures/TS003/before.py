def test_user():
    user = load()
    assert user.name == "a"
    assert user.age == 3
