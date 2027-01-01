"""What several test files share: fakes of the outside world, and the steps they repeat.

A test file never imports from another one: what two of them need lives here. The fixtures are
imported by name where they are used: ``from support.servers import setup as setup``.
"""
