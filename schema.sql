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

-- Wie : Yvo von Berg
-- Datum : 11-05-2021
-- Waarom : ZKVI audit logging wordt straks ook gebruikt door harrie-5 en deze tabel kan worden ingezien door een nieuwe service.

ALTER TABLE public.bsn_name_audit_log RENAME TO audit_trails;
ALTER TABLE public.audit_trails ADD bsn_external character varying(255);

-- Wie : Yvo von Berg
-- Datum : 14-05-2021
-- Waarom : ZKVI audit logging extra velden

-- Gebeurtenis (7.2.1) zie kopje 'Gebeurtenis-codes'
-- https://github.com/91divoc-ln/documentatie/wiki/Beleid-Verslaglegging-en-monitoren
CREATE TYPE public.type_audit_trail_event_code AS ENUM (
    '010001',
    '010002',
    '010003',
    '030001',
    '020001',
    '020002',
    '020003',
    '020012',
    '020013',
    '050001'
);

-- Handeling (bijvoorbeeld: inzage, verwijdering, mutatie) (7.2.2) CRUDE (create, read, update, delete, execute)
CREATE TYPE public.type_audit_trail_action_code AS ENUM (
    'CREATE',
    'READ',
    'UPDATE',
    'DELETE',
    'EXECUTE'
);

-- event code
ALTER TABLE public.audit_trails ADD event_code type_audit_trail_event_code;

-- action code
ALTER TABLE public.audit_trails ADD action_code type_audit_trail_action_code;

-- allowed admin view: 
-- N.B. Ook inzage in het log resulteert in een nieuw log-record. Bij inzage door de persoon is deze onzichtbaar voor de verantwoordelijke. Inzage door verantwoordelijke zijn wel zichtbaar voor de persoon.
ALTER TABLE public.audit_trails ADD allowed_admin_view boolean;

-- Datum : 25-05-2021
-- Waarom : Audit trails failed status, zodat we daar straks op kunnen zoeken
-- Wie : Yvo von Berg

ALTER TABLE public.audit_trails ADD COLUMN failed boolean default false;