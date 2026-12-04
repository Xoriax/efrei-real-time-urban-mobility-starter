-- Historique des snapshots. Les {variables} viennent de la configuration.
CREATE KEYSPACE IF NOT EXISTS {keyspace}
WITH replication = {{'class': 'NetworkTopologyStrategy', '{datacenter}': {replication_factor}}};

CREATE TABLE IF NOT EXISTS {keyspace}.vehicle_snapshots (
    day              date,
    bucket           int,
    snapshot_ts      timestamp,
    bike_id          text,
    vehicle_type_id  text,
    lat              double,
    lon              double,
    battery_percent  double,
    battery_level    text,
    range_km         double,
    is_disabled      boolean,
    is_reserved      boolean,
    is_available     boolean,
    last_reported    timestamp,
    is_stale         boolean,
    PRIMARY KEY ((day, bucket), snapshot_ts, bike_id)
) WITH CLUSTERING ORDER BY (snapshot_ts DESC, bike_id ASC)
  AND default_time_to_live = 604800
  AND compaction = {{'class': 'TimeWindowCompactionStrategy',
                     'compaction_window_unit': 'DAYS', 'compaction_window_size': 1}};
