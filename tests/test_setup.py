def test_project_packages_import() -> None:
    import app
    import engine

    assert (app.__name__, engine.__name__) == ("app", "engine")
