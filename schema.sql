-- Datum : 14-04-2021
-- Waarom : Setup monster_db users
-- Wie   : Anne Jan / Rob

CREATE TABLE public.bsn_name_audit_log (
  user_email VARCHAR(128) NOT NULL,
  request text not null,
  created_at timestamp(0) NOT NULL default current_timestamp
);

REVOKE ALL ON TABLE public.bsn_name_audit_log FROM monster;
GRANT INSERT ON TABLE public.bsn_name_audit_log TO monster;

-- Wie : Anne Jan
-- Datum : 26-04-2021
-- Waarom : ZKVI backend table

CREATE TABLE public.dossiers (
	bsn_external character varying(255) NOT NULL,
        lot_number character varying(255),
        vaccine_name character varying(255),
	first_vaccination date,
        second_vaccination date,
	notes text
);

REVOKE ALL ON TABLE public.dossiers FROM monster;
GRANT SELECT ON TABLE public.dossiers TO monster;

-- Wie : Max Vasterd
-- Datum : 03-05-2021
-- Waarom : Consistency met vaccinations tabel
-- https://github.com/91divoc-ln/databases/pull/141

ALTER TABLE dossiers
RENAME COLUMN notes TO note;