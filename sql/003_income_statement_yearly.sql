SELECT
    EXTRACT(YEAR FROM l.post_date)::int AS year,
    SUM(
        CASE
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '4'
                 AND l.type_code = 'Credit' THEN l.amount
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '4'
                 AND l.type_code = 'Debit' THEN -l.amount
            ELSE 0
        END
    ) AS revenue,
    SUM(
        CASE
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '5'
                 AND l.type_code = 'Debit' THEN l.amount
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '5'
                 AND l.type_code = 'Credit' THEN -l.amount
            ELSE 0
        END
    ) AS expense,
    SUM(
        CASE
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '4'
                 AND l.type_code = 'Credit' THEN l.amount
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '4'
                 AND l.type_code = 'Debit' THEN -l.amount
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '5'
                 AND l.type_code = 'Debit' THEN -l.amount
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '5'
                 AND l.type_code = 'Credit' THEN l.amount
            ELSE 0
        END
    ) AS net_income
FROM journal_line AS l
JOIN account AS a ON a.account_id = l.account_id
GROUP BY 1
ORDER BY 1;