import { describe, expect, it } from "vitest";
import { registerSchema, safeNext } from "./account";

const valid = {
  display_name: "Riya",
  email: "riya@example.com",
  password: "correct-horse-42",
  age_confirmed: true,
  privacy_accepted: true,
  reward_reminders: false,
};

describe("registration form", () => {
  it("accepts valid details", () => expect(registerSchema.safeParse(valid).success).toBe(true));

  it.each([
    [{ display_name: "  " }, "display_name"],
    [{ email: "nope" }, "email"],
    [{ password: "short" }, "password"],
    [{ age_confirmed: false }, "age_confirmed"],
    [{ privacy_accepted: false }, "privacy_accepted"],
  ])("rejects %o", (change, field) => {
    const result = registerSchema.safeParse({ ...valid, ...change });
    expect(result.error?.issues[0].path).toEqual([field]);
  });
});

describe("return address after login", () => {
  it("accepts only paths on this site", () => {
    expect(safeNext("/purchases/1?a=b", "/dashboard")).toBe("/purchases/1?a=b");
    for (const bad of [
      null,
      "",
      "https://evil.example",
      "//evil.example",
      "/\\evil.example",
      "javascript:x",
    ]) {
      expect(safeNext(bad, "/dashboard")).toBe("/dashboard");
    }
  });
});
