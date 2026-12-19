const assert=require("node:assert/strict");
const {parseCSV,audit,report}=require("./app.js");

const valid="name,age\\nAna,31\\nLuis,42\\n";
const parsed=parseCSV(valid);
assert.equal(parsed.rows.length,3);
assert.equal(parsed.rows[0][0],"name");
const good=audit(valid,"valid.csv",valid.length);
assert.equal(good.columns,2);
assert.equal(good.rows,2);
assert.equal(good.issues,0);

const bad="name,name,\\nAna,31,\\nX,Y\\n,,\\n";
const result=audit(bad,"bad.csv",bad.length);
assert.equal(result.duplicateHeaders.length,1);
assert.equal(result.emptyHeaders.length,1);
assert.equal(result.inconsistent.length,1);
assert.equal(result.blankRows,1);
assert.ok(result.missing>=2);

const duplicate=audit("a,b\\n1,2\\n1,2\\n","duplicates.csv",16);
assert.equal(duplicate.duplicateRows.length,1);
assert.throws(()=>audit("", "empty.csv",0),/vacío/);
assert.throws(()=>parseCSV('a,b\\n"unterminated,2'),/sin cerrar/);
assert.equal(parseCSV("a;b\\n1;2\\n").delimiter,";");
assert.equal(parseCSV("a\\tb\\n1\\t2\\n").delimiter,"\\t");
assert.match(report(result),/CSV AUDIT/);
console.log("PASS: valid, malformed, empty, delimiter, duplicate, empty-cell and report tests.");
