-- Eseguito da Postgres solo alla prima inizializzazione del volume.
-- Database separato per i test automatici: pytest lo svuota a ogni esecuzione.
CREATE DATABASE travel_budget_test OWNER travel_app;
