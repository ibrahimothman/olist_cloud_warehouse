select
    cast(format_date('%Y%m%d', full_date) as int64) as date_key,
    full_date,

    extract(year from full_date) as year,
    extract(quarter from full_date) as quarter_number,
    extract(month from full_date) as month_number,
    format_date('%B', full_date) as month_name,
    extract(day from full_date) as day_of_month,
    mod(extract(dayofweek from full_date) + 5, 7) + 1 as day_of_week,
    format_date('%A', full_date) as day_name,
    extract(dayofyear from full_date) as day_of_year,
    extract(isoweek from full_date) as week_of_year,
    extract(dayofweek from full_date) in (1, 7) as is_weekend

from unnest(generate_date_array('2016-01-01', '2019-12-31')) as full_date
