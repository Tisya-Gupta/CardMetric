import { describe, expect, it } from "vitest";
import { factsText, GROUPS, parseFacts, summarise, toPayload } from "./rule-fields";

const tests = GROUPS.find((group) => group.key === "test_cases")!;

describe("user answers in test calculations", () => {
  it("turns typed answers into true and false", () => {
    expect(parseFacts("plus_member=yes, STUDENT=no")).toEqual({ PLUS_MEMBER: true, STUDENT: false });
    expect(parseFacts("")).toEqual({});
  });

  it("shows stored answers the way they are typed", () => {
    expect(factsText({ PLUS_MEMBER: true, STUDENT: false })).toBe("PLUS_MEMBER=yes, STUDENT=no");
  });

  it("goes through the form unchanged", () => {
    const stored = { case_key: "a", amount: "100", facts: { PLUS_MEMBER: true } };
    expect(toPayload(tests.fields, stored)).toEqual(stored);
    expect(summarise(tests.fields, stored)).toContain("User answers: PLUS_MEMBER=yes");
  });
});
