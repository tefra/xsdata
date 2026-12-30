import gc


def pytest_collection_finish() -> None:
    gc.collect()
    gc.freeze()


def pytest_runtest_logstart() -> None:
    # Forget the models of the last test, xsdata searches all the classes that are loaded.
    # One round can miss some, like the ones of a test that caught an error.
    while gc.collect():
        pass
