with all_extensions (db, ext) as (
    select e.db_name, t.value
    from wiki_extensions e, json_each(e.data, '$.extensions') as t
),
ranked as (
    select
        e.ext,
        e.db,
        row_number() over (
            partition by e.ext
            order by json_extract(s.data, '$.active_users') desc
        ) as rn,
        json_extract(s.data, '$.active_users') as au,
        json_extract(s.data, '$.articles') as ar
    from all_extensions e
    join wiki_statistics s on e.db = s.db_name
)
select ext, db, au, ar
from ranked
where rn <= 10 and ext in ('cargo', 'flaggedrevs', 'pageforms', 'semanticmediawiki', 'blogpage', 'socialprofile')
order by ext, rn;
