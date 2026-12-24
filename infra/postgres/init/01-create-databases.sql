-- Runs only on the first start of an empty data volume.
-- To re-run it: docker compose down -v (this deletes all data).
-- One database per service: no service reads another service's tables.
CREATE DATABASE auth_db;
CREATE DATABASE class_db;
CREATE DATABASE exercise_db;
CREATE DATABASE learning_db;
-- Phase 11. A volume made before it has no notification_db: notification-service then creates it on start.
CREATE DATABASE notification_db;
