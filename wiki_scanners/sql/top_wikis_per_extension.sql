-- Top 10 wikis for every extension, ranked by active users, then article count.
-- Closed and deleted wikis are left out.
with all_extensions (db, ext) as (
    select e.db_name, t.value
    from wiki_extensions e, json_each(e.data, '$.extensions') as t
),
ranked as (
    select
        e.ext,
        e.db,
        w.site_name,
        row_number() over (
            partition by e.ext
            order by json_extract(s.data, '$.active_users') desc,
                     json_extract(s.data, '$.articles') desc,
                     e.db
        ) as rn
    from all_extensions e
    join wiki_statistics s on e.db = s.db_name
    join all_wikis w on e.db = w.db_name
    where w.state not like '%closed%' and w.state not like '%deleted%'
)
select ext, db, site_name
from ranked
where rn <= 10
order by ext, rn;
