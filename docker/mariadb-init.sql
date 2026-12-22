-- Runs once, when the MariaDB container creates its database.
-- Lets the app's user create Django's test database, so the tests can be
-- run inside the container: docker compose exec web python manage.py test news
GRANT ALL PRIVILEGES ON `test_truth_reckoning`.* TO 'truth_reckoning_user'@'%';
FLUSH PRIVILEGES;
