select customer_id, count(*) as order_count from raw_olist.orders
group by customer_id
having count(*) > 1
order by order_count desc
limit 10;

-- Every order references an existing customer record
select raw_olist.orders.order_id, raw_olist.customers.customer_id from raw_olist.orders 
left join raw_olist.customers 
on raw_olist.orders.customer_id = raw_olist.customers.customer_id
where raw_olist.customers.customer_id is null;

-- An order has one current order_status
select order_id, order_status from raw_olist.orders
group by order_id, order_status
having count(*) > 1;

--  select unique order_statuses
select count(distinct order_status) from raw_olist.orders;

-- The table contains snapshots rather than separate status-event rows
select order_id, order_status, created_at from raw_olist.orders

-- check if (order_id, order_item) is a unique key
select order_id, order_item_id from raw_olist.order_items
group by order_id, order_item_id
having count(*) > 1;

-- check if order_item_id is a unique key
select order_item_id from raw_olist.order_items
group by order_item_id
having count(*) > 1;

-- order item id alwasy starts with 1 for each order
select order_id, min(order_item_id) as min_order_item_id 
from raw_olist.order_items
group by order_id
having min(order_item_id) != 1;

-- 
select 
    raw_olist.order_items.order_id, 
    raw_olist.order_items.order_item_id
from raw_olist.order_items
left join raw_olist.orders
on raw_olist.order_items.order_id = raw_olist.orders.order_id
where raw_olist.orders.order_id is null;

-- every product id is referenced by a product record
select raw_olist.order_items.product_id, raw_olist.products.product_id 
from raw_olist.order_items
left join raw_olist.products
on raw_olist.order_items.product_id = raw_olist.products.product_id
where raw_olist.products.product_id is null;


-- every seller id is referenced by a seller record
select raw_olist.order_items.seller_id, raw_olist.sellers.seller_id 
from raw_olist.order_items
left join raw_olist.sellers
on raw_olist.order_items.seller_id = raw_olist.sellers.seller_id
where raw_olist.sellers.seller_id is null;

-- some orders have no order items
select raw_olist.orders.order_id, raw_olist.order_items.order_id 
from raw_olist.orders
left join raw_olist.order_items
on raw_olist.orders.order_id = raw_olist.order_items.order_id
where raw_olist.order_items.order_id is null;

-- some order items have no order
select raw_olist.order_items.order_id, raw_olist.orders.order_id 
from raw_olist.order_items
left join raw_olist.orders
on raw_olist.order_items.order_id = raw_olist.orders.order_id

-- count of unique order ids
select count(distinct order_id) from raw_olist.order_items;

-- any items raw is exact duplicate
select 
    order_id, 
    order_item_id, 
    product_id, 
    seller_id, 
    price, 
    freight_value 
from raw_olist.order_items
where order_id is not null 
and order_item_id is not null 
and product_id is not null 
and seller_id is not null 
and price is not null 
and freight_value is not null 
group by order_id, order_item_id, product_id, seller_id, price, freight_value
having count(*) > 1;


-- let's see the order status for those with no order items
select 
    raw_olist.orders.order_id, 
    raw_olist.orders.order_status, 
    raw_olist.order_items.order_id 
from raw_olist.orders
left join raw_olist.order_items
on raw_olist.orders.order_id = raw_olist.order_items.order_id
where raw_olist.order_items.order_id is null 
and raw_olist.orders.order_status not in ('canceled', 'unavailable');

--  verufy items numbering has no gaps by comparing the count with max
select 
    order_id, count(*) as item_count, max(order_item_id) as max_order_item_id 
from raw_olist.order_items
group by order_id
having count(*) != max(order_item_id);

-- verify items numbering has no gaps by comparing the count with max
select 
    order_id, count(*) as item_count, max(order_item_id) as max_order_item_id 
from raw_olist.order_items
group by order_id
having count(*) != max(order_item_id);

-- check (order_id, product_id, and seller_id) is a unique key
select order_id, product_id, seller_id from raw_olist.order_items
group by order_id, product_id, seller_id
having count(*) > 1;

-- show product_id and seller_id with quantity for each order
-- the order_items table's grain is one row per per unit so quantity is extra rows
-- there is no "quantity" column in the order_items table
select order_id, product_id, seller_id,
    count(*) as quantity
from raw_olist.order_items
group by order_id, product_id, seller_id
having count(*) > 1;

-- products: product_id is always present
select *
from raw_olist.products
where product_id is null
   or btrim(product_id) = '';

-- products: product_id is unique
select product_id, count(*) as row_count
from raw_olist.products
group by product_id
having count(*) > 1;

-- products: exact duplicate rows
select
    product_id,
    product_category_name,
    product_name_lenght,
    product_description_lenght,
    product_photos_qty,
    product_weight_g,
    product_length_cm,
    product_height_cm,
    product_width_cm,
    count(*) as duplicate_count
from raw_olist.products
group by
    product_id,
    product_category_name,
    product_name_lenght,
    product_description_lenght,
    product_photos_qty,
    product_weight_g,
    product_length_cm,
    product_height_cm,
    product_width_cm
having count(*) > 1;

-- products: never referenced by order_items
select p.product_id
from raw_olist.products p
left join raw_olist.order_items i
    on i.product_id = p.product_id
where i.product_id is null;

-- products: each product has only one descriptive record
select
    product_id,
    count(*) as row_count,
    count(distinct product_category_name) as category_variants,
    count(distinct product_name_lenght) as name_length_variants,
    count(distinct product_description_lenght) as description_length_variants,
    count(distinct product_photos_qty) as photos_qty_variants,
    count(distinct product_weight_g) as weight_variants,
    count(distinct product_length_cm) as length_variants,
    count(distinct product_height_cm) as height_variants,
    count(distinct product_width_cm) as width_variants
from raw_olist.products
group by product_id
having count(*) > 1
    or count(distinct product_category_name) > 1
    or count(distinct product_name_lenght) > 1
    or count(distinct product_description_lenght) > 1
    or count(distinct product_photos_qty) > 1
    or count(distinct product_weight_g) > 1
    or count(distinct product_length_cm) > 1
    or count(distinct product_height_cm) > 1
    or count(distinct product_width_cm) > 1;

-- sellers: seller_id is always present
select *
from raw_olist.sellers
where seller_id is null
   or btrim(seller_id) = '';

-- sellers: seller_id is unique
select seller_id, count(*) as row_count
from raw_olist.sellers
group by seller_id
having count(*) > 1;

-- sellers: exact duplicate rows
select
    seller_id,
    seller_zip_code_prefix,
    seller_city,
    seller_state,
    count(*) as duplicate_count
from raw_olist.sellers
group by
    seller_id,
    seller_zip_code_prefix,
    seller_city,
    seller_state
having count(*) > 1;

-- sellers: never referenced by order_items
select s.seller_id
from raw_olist.sellers s
left join raw_olist.order_items i
    on i.seller_id = s.seller_id
where i.seller_id is null;

-- sellers: each seller has only one location record
select
    seller_id,
    count(*) as row_count,
    count(distinct seller_zip_code_prefix) as zip_variants,
    count(distinct seller_city) as city_variants,
    count(distinct seller_state) as state_variants
from raw_olist.sellers
group by seller_id
having count(*) > 1
    or count(distinct seller_zip_code_prefix) > 1
    or count(distinct seller_city) > 1
    or count(distinct seller_state) > 1;

-- customers: location completeness
select
    count(*) as customer_rows,
    count(*) filter (where customer_id is null or btrim(customer_id) = '') as missing_customer_id,
    count(*) filter (where customer_unique_id is null or btrim(customer_unique_id) = '') as missing_customer_unique_id,
    count(*) filter (where customer_zip_code_prefix is null or btrim(customer_zip_code_prefix) = '') as missing_zip,
    count(*) filter (where customer_city is null or btrim(customer_city) = '') as missing_city,
    count(*) filter (where customer_state is null or btrim(customer_state) = '') as missing_state
from raw_olist.customers;

-- customers: location formatting
select
    count(*) filter (where customer_city <> btrim(customer_city)) as city_untrimmed,
    count(*) filter (where customer_city ~ '\s{2,}') as city_internal_double_space,
    count(*) filter (where customer_state <> btrim(customer_state)) as state_untrimmed,
    count(*) filter (where customer_zip_code_prefix <> btrim(customer_zip_code_prefix)) as zip_untrimmed,
    count(*) filter (where customer_city <> lower(customer_city)) as city_not_lowercase,
    count(*) filter (where customer_state <> upper(customer_state)) as state_not_uppercase
from raw_olist.customers;

-- customers: state length
select length(customer_state) as state_len, count(*) as rows
from raw_olist.customers
group by length(customer_state)
order by state_len;

-- customers: state values
select customer_state, count(*) as rows
from raw_olist.customers
group by customer_state
order by customer_state;

-- customers: invalid Brazilian state codes
select customer_state, count(*) as rows
from raw_olist.customers
where customer_state is null
   or btrim(customer_state) = ''
   or customer_state not in (
        'AC','AL','AP','AM','BA','CE','DF','ES','GO','MA',
        'MT','MS','MG','PA','PB','PR','PE','PI','RJ','RN',
        'RS','RO','RR','SC','SP','SE','TO'
   )
group by customer_state
order by rows desc;

-- customers: ZIP prefix length
select length(customer_zip_code_prefix) as zip_len, count(*) as rows
from raw_olist.customers
group by length(customer_zip_code_prefix)
order by zip_len;

-- customers: ZIP prefix formatting
select
    count(*) filter (where customer_zip_code_prefix ~ '[^0-9]') as zip_non_digit,
    count(*) filter (where customer_zip_code_prefix ~ '^[0-9]+$') as zip_all_digits,
    count(*) filter (where length(customer_zip_code_prefix) < 5) as zip_shorter_than_5,
    count(*) filter (where length(customer_zip_code_prefix) > 5) as zip_longer_than_5,
    count(*) filter (where customer_zip_code_prefix ~ '^0') as zip_with_leading_zero
from raw_olist.customers;

-- customers: ZIP prefixes that are not 5 digits
select customer_zip_code_prefix, count(*) as rows
from raw_olist.customers
where customer_zip_code_prefix !~ '^[0-9]{5}$'
group by customer_zip_code_prefix
order by length(customer_zip_code_prefix), customer_zip_code_prefix
limit 50;

-- customers: city formatting issues
select customer_city, count(*) as rows
from raw_olist.customers
where customer_city ~ '\s{2,}'
   or customer_city <> btrim(customer_city)
   or customer_city ~ '[0-9]'
group by customer_city
order by rows desc
limit 50;

-- customers: conflicting location snapshots for the same persistent customer
select
    count(*) as people,
    count(*) filter (where customer_id_count > 1) as people_with_multiple_customer_ids,
    count(*) filter (where zip_variants > 1 or city_variants > 1 or state_variants > 1) as people_with_location_conflict,
    count(*) filter (where zip_variants > 1) as people_with_zip_conflict,
    count(*) filter (where city_variants > 1) as people_with_city_conflict,
    count(*) filter (where state_variants > 1) as people_with_state_conflict
from (
    select
        customer_unique_id,
        count(*) as customer_id_count,
        count(distinct customer_zip_code_prefix) as zip_variants,
        count(distinct customer_city) as city_variants,
        count(distinct customer_state) as state_variants
    from raw_olist.customers
    group by customer_unique_id
) t;

-- customers: sample conflicting address snapshots
select
    customer_unique_id,
    customer_id,
    customer_zip_code_prefix,
    customer_city,
    customer_state
from raw_olist.customers
where customer_unique_id in (
    select customer_unique_id
    from raw_olist.customers
    group by customer_unique_id
    having count(distinct customer_zip_code_prefix) > 1
        or count(distinct customer_city) > 1
        or count(distinct customer_state) > 1
    limit 10
)
order by customer_unique_id, customer_id;

-- get orders of a customer_unqiue_id '0178b244a5c281fb2ade54038dd4b161'
select 
    orders.order_id, 
    orders.order_purchase_timestamp,
    customers.customer_unique_id,
    customers.customer_city,
    customers.customer_state
from raw_olist.orders as orders
left join raw_olist.customers as customers
on orders.customer_id = customers.customer_id
where customers.customer_unique_id = '0178b244a5c281fb2ade54038dd4b161'
order by orders.order_purchase_timestamp asc;

-- orders: counts for each status
select order_status, count(*) as orders
from raw_olist.orders
group by order_status
order by orders desc;

-- orders: purchase date range
select
    min(order_purchase_timestamp) as min_purchase,
    max(order_purchase_timestamp) as max_purchase
from raw_olist.orders;

-- orders: missing timestamps grouped by status
select
    order_status,
    count(*) as orders,
    count(*) filter (where order_purchase_timestamp is null) as missing_purchase,
    count(*) filter (where order_approved_at is null) as missing_approved,
    count(*) filter (where order_delivered_carrier_date is null) as missing_carrier,
    count(*) filter (where order_delivered_customer_date is null) as missing_customer_delivery,
    count(*) filter (where order_estimated_delivery_date is null) as missing_estimated
from raw_olist.orders
group by order_status
order by orders desc;

-- orders: approval before purchase
select order_id, order_status, order_purchase_timestamp, order_approved_at
from raw_olist.orders
where order_approved_at is not null
  and order_purchase_timestamp is not null
  and order_approved_at < order_purchase_timestamp;

-- orders: carrier handoff before approval
select order_id, order_status, order_approved_at, order_delivered_carrier_date
from raw_olist.orders
where order_delivered_carrier_date is not null
  and order_approved_at is not null
  and order_delivered_carrier_date < order_approved_at;

-- orders: customer delivery before carrier handoff
select order_id, order_status, order_delivered_carrier_date, order_delivered_customer_date
from raw_olist.orders
where order_delivered_customer_date is not null
  and order_delivered_carrier_date is not null
  and order_delivered_customer_date < order_delivered_carrier_date;

-- orders: delivery before purchase
select order_id, order_status, order_purchase_timestamp, order_delivered_customer_date
from raw_olist.orders
where order_delivered_customer_date is not null
  and order_purchase_timestamp is not null
  and order_delivered_customer_date < order_purchase_timestamp;

-- orders: delivered missing delivery timestamps
select order_id, order_status, order_delivered_carrier_date, order_delivered_customer_date
from raw_olist.orders
where order_status = 'delivered'
  and (order_delivered_carrier_date is null
       or order_delivered_customer_date is null);

-- orders: non-delivered containing customer delivery timestamps
select order_id, order_status, order_delivered_customer_date
from raw_olist.orders
where order_status <> 'delivered'
  and order_delivered_customer_date is not null;

-- orders: delivered after estimated delivery date
select
    order_id,
    order_estimated_delivery_date,
    order_delivered_customer_date,
    order_delivered_customer_date - order_estimated_delivery_date as delay
from raw_olist.orders
where order_status = 'delivered'
  and order_delivered_customer_date is not null
  and order_estimated_delivery_date is not null
  and order_delivered_customer_date > order_estimated_delivery_date;

-- orders: without items, grouped by status
select o.order_status, count(*) as orders_without_items
from raw_olist.orders o
left join raw_olist.order_items i
  on i.order_id = o.order_id
where i.order_id is null
group by o.order_status
order by orders_without_items desc;

-- orders: zero-duration lifecycle intervals
select
    count(*) filter (
        where order_approved_at is not null
          and order_approved_at = order_purchase_timestamp
    ) as zero_purchase_to_approved,
    count(*) filter (
        where order_delivered_carrier_date is not null
          and order_approved_at is not null
          and order_delivered_carrier_date = order_approved_at
    ) as zero_approved_to_carrier,
    count(*) filter (
        where order_delivered_customer_date is not null
          and order_delivered_carrier_date is not null
          and order_delivered_customer_date = order_delivered_carrier_date
    ) as zero_carrier_to_customer
from raw_olist.orders;

-- order_items: missing, zero, or negative prices
select
    count(*) as item_rows,
    count(*) filter (where price is null) as missing_price,
    count(*) filter (where price = 0) as zero_price,
    count(*) filter (where price < 0) as negative_price
from raw_olist.order_items;

-- order_items: missing, zero, or negative freight
select
    count(*) filter (where freight_value is null) as missing_freight,
    count(*) filter (where freight_value = 0) as zero_freight,
    count(*) filter (where freight_value < 0) as negative_freight
from raw_olist.order_items;

-- order_items: price and freight distributions
select
    'price' as metric,
    min(price) as min_value,
    percentile_cont(0.50) within group (order by price) as p50,
    percentile_cont(0.95) within group (order by price) as p95,
    percentile_cont(0.99) within group (order by price) as p99,
    max(price) as max_value
from raw_olist.order_items
union all
select
    'freight_value',
    min(freight_value),
    percentile_cont(0.50) within group (order by freight_value),
    percentile_cont(0.95) within group (order by freight_value),
    percentile_cont(0.99) within group (order by freight_value),
    max(freight_value)
from raw_olist.order_items;

-- order_items: items per order / basket size
select
    item_count,
    count(*) as orders
from (
    select order_id, count(*) as item_count
    from raw_olist.order_items
    group by order_id
) t
group by item_count
order by item_count;

-- order_items: repeated products within an order
select
    count(*) as order_product_seller_groups,
    count(*) filter (where quantity > 1) as repeated_product_groups
from (
    select order_id, product_id, seller_id, count(*) as quantity
    from raw_olist.order_items
    group by order_id, product_id, seller_id
) t;

-- order_items: orders containing multiple sellers
select
    seller_count,
    count(*) as orders
from (
    select order_id, count(distinct seller_id) as seller_count
    from raw_olist.order_items
    group by order_id
) t
group by seller_count
order by seller_count;

-- order_items: shipping_limit_date vs purchase, approval, carrier
select
    count(*) filter (where i.shipping_limit_date is null) as missing_shipping_limit,
    count(*) filter (
        where i.shipping_limit_date is not null
          and o.order_purchase_timestamp is not null
          and i.shipping_limit_date < o.order_purchase_timestamp
    ) as limit_before_purchase,
    count(*) filter (
        where i.shipping_limit_date is not null
          and o.order_approved_at is not null
          and i.shipping_limit_date < o.order_approved_at
    ) as limit_before_approval,
    count(*) filter (
        where i.shipping_limit_date is not null
          and o.order_delivered_carrier_date is not null
          and o.order_delivered_carrier_date > i.shipping_limit_date
    ) as carrier_after_shipping_limit
from raw_olist.order_items i
join raw_olist.orders o
  on o.order_id = i.order_id;

-- order_items: price variation for the same product
select
    product_id,
    count(*) as item_rows,
    count(distinct seller_id) as sellers,
    count(distinct price) as distinct_prices,
    min(price) as min_price,
    max(price) as max_price,
    max(price) - min(price) as price_range
from raw_olist.order_items
group by product_id
having count(distinct price) > 1
order by price_range desc
limit 20;

-- products: missing categories
select count(*) as missing_category
from raw_olist.products
where product_category_name is null
   or btrim(product_category_name) = '';

-- products: categories missing from English translation
select distinct p.product_category_name
from raw_olist.products p
left join raw_olist.product_category_name_translation t
  on t.product_category_name = p.product_category_name
where p.product_category_name is not null
  and btrim(p.product_category_name) <> ''
  and t.product_category_name is null
order by p.product_category_name;

-- products: category frequency
select
    coalesce(p.product_category_name, '(missing)') as product_category_name,
    count(*) as products
from raw_olist.products p
group by coalesce(p.product_category_name, '(missing)')
order by products desc;

-- products: missing weight and dimensions
select
    count(*) filter (where product_weight_g is null) as missing_weight,
    count(*) filter (where product_length_cm is null) as missing_length,
    count(*) filter (where product_height_cm is null) as missing_height,
    count(*) filter (where product_width_cm is null) as missing_width
from raw_olist.products;

-- products: zero or negative measurements
select
    count(*) filter (where product_weight_g = 0) as zero_weight,
    count(*) filter (where product_weight_g < 0) as negative_weight,
    count(*) filter (where product_length_cm = 0) as zero_length,
    count(*) filter (where product_length_cm < 0) as negative_length,
    count(*) filter (where product_height_cm = 0) as zero_height,
    count(*) filter (where product_height_cm < 0) as negative_height,
    count(*) filter (where product_width_cm = 0) as zero_width,
    count(*) filter (where product_width_cm < 0) as negative_width
from raw_olist.products;

-- products: measurement completeness patterns
select
    (product_weight_g is not null) as has_weight,
    (product_length_cm is not null) as has_length,
    (product_height_cm is not null) as has_height,
    (product_width_cm is not null) as has_width,
    count(*) as products
from raw_olist.products
group by 1, 2, 3, 4
order by products desc;

-- products: missing descriptive fields
select
    count(*) filter (where product_name_lenght is null) as missing_name_length,
    count(*) filter (where product_description_lenght is null) as missing_description_length,
    count(*) filter (where product_photos_qty is null) as missing_photos_qty
from raw_olist.products;

-- products: whether missing descriptive fields occur together
select
    (product_category_name is null or btrim(product_category_name) = '') as missing_category,
    (product_name_lenght is null) as missing_name_length,
    (product_description_lenght is null) as missing_description_length,
    (product_photos_qty is null) as missing_photos_qty,
    count(*) as products
from raw_olist.products
group by 1, 2, 3, 4
order by products desc;

-- products: sales volume of incomplete descriptive records
select
    case
        when p.product_category_name is null
          or btrim(p.product_category_name) = '' then 'missing_descriptive_fields'
        else 'has_descriptive_fields'
    end as product_class,
    count(distinct p.product_id) as products,
    count(i.*) as item_rows,
    count(distinct i.order_id) as orders,
    round(sum(i.price), 2) as item_revenue
from raw_olist.products p
left join raw_olist.order_items i
  on i.product_id = p.product_id
group by 1
order by 1;

-- sellers: missing location fields
select
    count(*) as seller_rows,
    count(*) filter (where seller_zip_code_prefix is null or btrim(seller_zip_code_prefix) = '') as missing_zip,
    count(*) filter (where seller_city is null or btrim(seller_city) = '') as missing_city,
    count(*) filter (where seller_state is null or btrim(seller_state) = '') as missing_state
from raw_olist.sellers;

-- sellers: whitespace and case
select
    count(*) filter (where seller_city <> btrim(seller_city)) as city_untrimmed,
    count(*) filter (where seller_city ~ '\s{2,}') as city_internal_double_space,
    count(*) filter (where seller_state <> btrim(seller_state)) as state_untrimmed,
    count(*) filter (where seller_zip_code_prefix <> btrim(seller_zip_code_prefix)) as zip_untrimmed,
    count(*) filter (where seller_city <> lower(seller_city)) as city_not_lowercase,
    count(*) filter (where seller_state <> upper(seller_state)) as state_not_uppercase
from raw_olist.sellers;

-- sellers: invalid Brazilian state codes
select seller_state, count(*) as sellers
from raw_olist.sellers
where seller_state is null
   or btrim(seller_state) = ''
   or seller_state not in (
        'AC','AL','AP','AM','BA','CE','DF','ES','GO','MA',
        'MT','MS','MG','PA','PB','PR','PE','PI','RJ','RN',
        'RS','RO','RR','SC','SP','SE','TO'
   )
group by seller_state
order by sellers desc;

-- sellers: ZIP prefixes that are not five-digit numeric
select seller_zip_code_prefix, count(*) as sellers
from raw_olist.sellers
where seller_zip_code_prefix !~ '^[0-9]{5}$'
group by seller_zip_code_prefix
order by sellers desc;

-- sellers: ZIP prefixes absent from geolocation
select s.seller_id, s.seller_zip_code_prefix, s.seller_city, s.seller_state
from raw_olist.sellers s
left join raw_olist.geolocation g
  on g.geolocation_zip_code_prefix = s.seller_zip_code_prefix
where g.geolocation_zip_code_prefix is null;

-- sellers: same ZIP prefix with different cities
select
    seller_zip_code_prefix,
    count(distinct seller_city) as city_variants,
    count(*) as sellers
from raw_olist.sellers
group by seller_zip_code_prefix
having count(distinct seller_city) > 1
order by city_variants desc, sellers desc;

-- sellers: distribution by state
select seller_state, count(*) as sellers
from raw_olist.sellers
group by seller_state
order by sellers desc;

-- sellers: items and orders per seller
select
    s.seller_id,
    count(i.*) as item_rows,
    count(distinct i.order_id) as orders
from raw_olist.sellers s
left join raw_olist.order_items i
  on i.seller_id = s.seller_id
group by s.seller_id
order by item_rows desc
limit 20;

-- temporal: purchase min/max
select
    min(order_purchase_timestamp) as min_purchase,
    max(order_purchase_timestamp) as max_purchase
from raw_olist.orders;

-- temporal: orders per month
select
    date_trunc('month', order_purchase_timestamp)::date as month,
    count(*) as orders
from raw_olist.orders
group by 1
order by 1;

-- temporal: orders per day
select
    order_purchase_timestamp::date as purchase_date,
    count(*) as orders
from raw_olist.orders
group by 1
having count(*) < 1;

-- temporal: milestone min/max
select
    min(order_purchase_timestamp) as min_purchase,
    max(order_purchase_timestamp) as max_purchase,
    min(order_approved_at) as min_approved,
    max(order_approved_at) as max_approved,
    min(order_delivered_carrier_date) as min_carrier,
    max(order_delivered_carrier_date) as max_carrier,
    min(order_delivered_customer_date) as min_customer_delivery,
    max(order_delivered_customer_date) as max_customer_delivery,
    min(order_estimated_delivery_date) as min_estimated,
    max(order_estimated_delivery_date) as max_estimated
from raw_olist.orders;

-- temporal: shipping-limit dates outside purchase period
select
    min(shipping_limit_date) as min_shipping_limit,
    max(shipping_limit_date) as max_shipping_limit
from raw_olist.order_items;

