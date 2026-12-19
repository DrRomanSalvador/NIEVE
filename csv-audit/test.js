const assert=require("node:assert/strict");const {parseCSV,audit,report}=require("./app.js");
const valid="name,age\nAna,31\nLuis,42\n";const p=parseCSV(valid);assert.equal(p.rows.length,3);assert.equal(p.rows[0][0],"name");
const good=audit(valid,"valid.csv",valid.length);assert.equal(good.columns,2);assert.equal(good.rows,2);assert.equal(good.issues,0);
const bad="name,name,\nAna,31,\nAna,31,\nX,Y\n,,\n";const result=audit(bad,"bad.csv",bad.length);assert.equal(result.duplicateHeaders.length,1);assert.equal(result.emptyHeaders.length,1);assert.equal(result.inconsistent.length,1);assert.equal(result.duplicateRows.length,1);assert.equal(result.blankRows,1);assert.ok(result.missing>=2);
assert.throws(()=>parseCSV('a,b\n"unterminated,2'),/sin cerrar/);assert.match(report(result),/CSV AUDIT/);
console.log("PASS: CSV parsing, valid file, malformed structure, duplicates, empty rows and report.");