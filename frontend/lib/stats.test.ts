import assert from "node:assert/strict";
import { test } from "node:test";
import { bridgeGaps, meansDiffer, propsDiffer, wilson } from "./stats.ts";

const near = (actual: number, expected: number) => assert.ok(Math.abs(actual - expected) < 1e-3, `${actual} khác ${expected}`);

test("wilson: khoảng tin cậy 95%", () => {
  const [lo, hi] = wilson(5, 10);
  near(lo, 0.2366);
  near(hi, 0.7634);
});

test("wilson: 0% và 100% vẫn có khoảng rộng khi ít lượt", () => {
  assert.equal(wilson(0, 10)[0], 0);
  near(wilson(0, 10)[1], 0.2775);
  near(wilson(10, 10)[0], 0.7225);
  assert.deepEqual(wilson(0, 0), [0, 1]); // chưa có lượt nào: không biết gì
});

test("wilson: càng nhiều lượt khoảng càng hẹp", () => {
  const width = (k: number, n: number) => wilson(k, n)[1] - wilson(k, n)[0];
  assert.ok(width(50, 100) < width(5, 10));
});

test("propsDiffer: cùng tỉ lệ nhưng ít lượt thì chưa kết luận", () => {
  assert.equal(propsDiffer(10, 100, 30, 100), true);
  assert.equal(propsDiffer(1, 10, 3, 10), false);
});

test("propsDiffer: không chia cho 0", () => {
  assert.equal(propsDiffer(0, 0, 3, 10), false);
  assert.equal(propsDiffer(0, 10, 0, 20), false);
  assert.equal(propsDiffer(10, 10, 20, 20), false);
});

test("meansDiffer: so điểm sao trung bình hai kỳ", () => {
  assert.equal(meansDiffer([0, 0, 0, 20, 30], [30, 20, 0, 0, 0]), true);
  assert.equal(meansDiffer([1, 0, 1, 0, 1], [1, 0, 0, 1, 1]), false);
  assert.equal(meansDiffer([0, 0, 0, 0, 1], [1, 0, 0, 0, 0]), false); // mỗi kỳ một lượt: chưa đủ
  assert.equal(meansDiffer([0, 0, 0, 0, 0], [5, 5, 5, 5, 5]), false);
});

test("bridgeGaps: ô trống nằm trên đoạn thẳng nối hai trục kề", () => {
  const out = bridgeGaps([1, null, 1, 1, 1, 1])!;
  near(out[1], 0.5); // lục giác: hai trục kề cách 120 độ, trung điểm dây cung cách tâm cos(60°)
  assert.deepEqual([out[0], ...out.slice(2)], [1, 1, 1, 1, 1]);
});

test("bridgeGaps: không vẽ khi thiếu trục", () => {
  assert.equal(bridgeGaps([1, 1, null, null, null, null]), null);
  assert.equal(bridgeGaps([1, 1, 1, null, null, null, null, null]), null); // khoảng trống quá nửa vòng
});
