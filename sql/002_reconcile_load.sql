-- Read-only checks after loading canonical tables.
-- Do not add journal_line.amount and journal_distribution.amount together.

SELECT
    (SELECT COUNT(*) FROM account) AS accounts,
    (SELECT COUNT(*) FROM journal_batch) AS batches,
    (SELECT COUNT(*) FROM journal_line) AS lines,
    (SELECT COUNT(*) FROM journal_distribution) AS distributions;

SELECT type_code, COUNT(*) AS line_count, SUM(amount) AS total_amount
FROM journal_line
GROUP BY type_code
ORDER BY type_code;

SELECT COUNT(*) AS unbalanced_batches
FROM (
    SELECT journal_batch_id
    FROM journal_line
    GROUP BY journal_batch_id
    HAVING SUM(CASE WHEN type_code = 'Debit' THEN amount ELSE 0 END)
        <> SUM(CASE WHEN type_code = 'Credit' THEN amount ELSE 0 END)
) AS unbalanced;

SELECT COUNT(*) AS mismatched_lines
FROM journal_line AS line
JOIN (
    SELECT journal_line_id, SUM(amount) AS dist_sum
    FROM journal_distribution
    GROUP BY journal_line_id
) AS dist ON dist.journal_line_id = line.journal_line_id
WHERE line.amount <> dist.dist_sum;

SELECT COUNT(*) AS lines_without_distribution
FROM journal_line AS line
LEFT JOIN journal_distribution AS dist
    ON dist.journal_line_id = line.journal_line_id
WHERE dist.journal_distribution_id IS NULL;

SELECT batch.journal_batch_id, batch.ui_batch_id, batch.description
FROM journal_batch AS batch
LEFT JOIN journal_line AS line
    ON line.journal_batch_id = batch.journal_batch_id
WHERE line.journal_line_id IS NULL
ORDER BY batch.journal_batch_id;