select
    cast(format_date('%Y%m%d', date_day) as int64) as date_key,
    date_day,

    extract(year from date_day) as year,
    extract(quarter from date_day) as quarter_number,
    extract(month from date_day) as month_number,
    format_date('%B', date_day) as month_name,
    extract(day from date_day) as day_of_month,
    mod(extract(dayofweek from date_day) + 5, 7) + 1 as day_of_week,
    format_date('%A', date_day) as day_name,
    extract(dayofyear from date_day) as day_of_year,
    extract(isoweek from date_day) as week_of_year,
    extract(dayofweek from date_day) in (1, 7) as is_weekend

from unnest(generate_date_array('2016-01-01', '2019-12-31')) as date_day
