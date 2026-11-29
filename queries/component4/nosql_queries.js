// =====================================================================
// MediTrace - Component 4 Test, Part B: NoSQL queries (MongoDB 7, mongosh)
// Run:  mongosh meditrace nosql_queries.js     (or paste blocks into Compass > _MONGOSH)
// Each block starts with "// @Mn | title"; run_component4.py runs them one by one.
// =====================================================================

// @M1 | Log a QR scan (insertOne; the collection's $jsonSchema validator checks it)
db.scan_logs.insertOne({
  batch_no: "SP-PCM-2601", user_id: 5, org_id: 5, result: "GENUINE",
  db_hash: "5f1c…", chain_hash: "5f1c…", channel: "qr", scanned_at: new Date()
});

// @M2 | Suspicious scans in the last 7 days, newest first (filter + projection + sort)
db.scan_logs.find(
  { result: { $in: ["TAMPERED", "DUPLICATE", "UNKNOWN"] },
    scanned_at: { $gte: new Date(Date.now() - 7 * 24 * 3600 * 1000) } },
  { _id: 0, batch_no: 1, result: 1, org_id: 1, scanned_at: 1 }
).sort({ scanned_at: -1 });

// @M3 | Scan count per result (aggregation pipeline)
db.scan_logs.aggregate([
  { $group: { _id: "$result", scans: { $sum: 1 } } },
  { $sort: { scans: -1 } }
]);

// @M4 | Three nearest NGOs within 15 km of CarePlus Pharmacy, with distance ($geoNear on 2dsphere)
const pharmacy = db.organization_geo.findOne({ name: "CarePlus Pharmacy" });
db.organization_geo.aggregate([
  { $geoNear: { near: pharmacy.location, distanceField: "distance_m", maxDistance: 15000,
                spherical: true, query: { org_type: "NGO_CLINIC" } } },
  { $limit: 3 },
  { $project: { _id: 0, name: 1, city: 1, distance_km: { $round: [{ $divide: ["$distance_m", 1000] }, 2] } } }
]);

// @M5 | Prescriptions awaiting review, then confirm one (find + updateOne)
printjson(db.prescriptions.find(
  { confirmed_by_user: false },
  { _id: 1, user_id: 1, "extracted_medicines.matched_name": 1, "extracted_medicines.confidence": 1 }
).toArray());
const pending = db.prescriptions.findOne({ confirmed_by_user: false });
db.prescriptions.updateOne({ _id: pending._id }, { $set: { confirmed_by_user: true, confirmed_at: new Date() } });

// @M6 | Scans per day and result for the last 30 days ($match + $group on a formatted date)
db.scan_logs.aggregate([
  { $match: { scanned_at: { $gte: new Date(Date.now() - 30 * 24 * 3600 * 1000) } } },
  { $group: { _id: { day: { $dateToString: { format: "%Y-%m-%d", date: "$scanned_at" } }, result: "$result" },
              scans: { $sum: 1 } } },
  { $sort: { "_id.day": 1, "_id.result": 1 } }
]);

// @M7 | Index check: the batch lookup uses the (batch_no, scanned_at) index, not a collection scan
db.scan_logs.find({ batch_no: "SP-PCM-2601" }).sort({ scanned_at: -1 })
  .explain("executionStats").queryPlanner.winningPlan;
