# Makes this folder a regular package. Without it, a globally installed package that is also named "tests"
# (present on this PC for Python 3.10 and 3.13) is imported instead, and "from tests.test_comfy_connector" fails.
