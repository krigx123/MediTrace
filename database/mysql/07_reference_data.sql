USE meditrace;
INSERT INTO SCHEDULE_RULE (schedule_code, donation_allowed, min_shelf_life_days, description) VALUES
 ('OTC', TRUE, 30, 'Over-the-counter medicine; may be donated with at least 30 days of shelf life'),
 ('G',   TRUE, 30, 'Schedule G: to be taken under medical supervision; donatable'),
 ('H',   FALSE, 0, 'Schedule H: prescription-only; donation blocked'),
 ('H1',  FALSE, 0, 'Schedule H1: antibiotics / habit-forming; donation blocked'),
 ('X',   FALSE, 0, 'Schedule X: narcotic / psychotropic; donation blocked');
