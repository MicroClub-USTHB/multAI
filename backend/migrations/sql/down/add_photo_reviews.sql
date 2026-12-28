DROP TABLE IF EXISTS photo_reviews;
-- 'overruled' only exists with team reviews.
UPDATE photo_approvals SET decision = 'approved' WHERE decision = 'overruled';
