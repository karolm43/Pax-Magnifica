import { describe, expect, it } from "vitest";
import { parseErrorDetail } from "@/api/apiError";

describe("parseErrorDetail", () => {
  it("a 422 with a string detail shows that text", () => {
    expect(parseErrorDetail('{"detail":"You cannot play that card now."}', 422)).toBe(
      "You cannot play that card now.",
    );
  });

  it("a validation list detail becomes one player sentence, never raw JSON", () => {
    const raw = JSON.stringify({
      detail: [{ loc: ["body", "actor_id"], msg: "Field required", type: "missing" }],
    });
    const message = parseErrorDetail(raw, 422);
    expect(message).toBe("actor_id: Field required");
    expect(message).not.toContain("{");
  });

  it("a non-JSON body shows a generic sentence, never the body", () => {
    const message = parseErrorDetail("<html><body>boom secret internals</body></html>", 500);
    expect(message).toBe("The server hit an unexpected error - try again.");
    expect(message).not.toContain("boom");
    expect(message).not.toContain("<html>");
  });

  it("JSON without a detail shows a generic sentence, never the raw body or the code", () => {
    const message = parseErrorDetail('{"oops":"secret internals"}', 418);
    expect(message).toBe("The request was rejected - try again.");
    expect(message).not.toContain("secret");
    expect(message).not.toContain("418");
  });

  it("an empty body falls back by status without exposing the numeric code", () => {
    expect(parseErrorDetail("", 403)).toBe("You are not allowed to do that right now.");
    expect(parseErrorDetail("   ", 422)).toBe("The request was rejected - try again.");
  });
});
