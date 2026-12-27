-- SQLite. Times in Unix seconds. Use stop-level marked_past, never the end of the trip.
-- Do not condition on whether a prospective train will reach the destination.
WITH joined AS (
 SELECT t.trip_uid, t.route_id, s.stop_id, s.arrival_time AS arr,
        s.departure_time AS dep, s.marked_past AS passed,
        t.num_schedule_changes + t.num_schedule_rewrites AS changes,
        COUNT(*) OVER(PARTITION BY t.trip_uid,s.stop_id) AS copies
 FROM trips t INNER JOIN stops s ON s.trip_uid=t.trip_uid
 WHERE t.direction_id=1 AND t.route_id IN ('1','2','3')
 AND s.stop_id IN ('116S','117S','118S','119S','120S','123S','127S','128S')
)
SELECT *,
 CASE WHEN copies>1 THEN 'ambiguous'
      WHEN passed IS NULL OR COALESCE(dep,arr) IS NULL THEN 'missing'
      WHEN passed-COALESCE(dep,arr) NOT BETWEEN -90 AND 300 THEN 'stale'
      WHEN arr>dep THEN 'negative_dwell'
      ELSE 'usable' END AS status
FROM joined
ORDER BY trip_uid, stop_id;
