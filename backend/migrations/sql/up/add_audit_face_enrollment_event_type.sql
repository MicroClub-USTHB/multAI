-- face_enrollment.attempt has been sent by the API since enrolment auditing
-- was added, but the enum never got it: every such event failed to insert.
ALTER TYPE audit_event_type ADD VALUE IF NOT EXISTS 'face_enrollment.attempt';
