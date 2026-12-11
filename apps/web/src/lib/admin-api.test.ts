import { afterEach, describe, expect, it, vi } from "vitest";

import { SessionExpiredError, adminApi, adminLogin, getAdminSession, storeAdminSession } from "./admin-api";

function json(status: number, body: unknown) {
  return Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

const SESSION = { access_token: "a1", refresh_token: "r1", expires_at: 1, email: "admin@example.com" };

afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

describe("admin API client", () => {
  it("stores the session after login and sends the bearer token", async () => {
    const fetchMock = vi.fn().mockImplementationOnce(() => json(200, SESSION)).mockImplementationOnce(() => json(200, []));
    vi.stubGlobal("fetch", fetchMock);
    await adminLogin("admin@example.com", "pw");
    expect(getAdminSession()?.email).toBe("admin@example.com");
    await adminApi.listVehicles();
    expect(fetchMock.mock.calls[1][1].headers.Authorization).toBe("Bearer a1");
  });

  it("refreshes once on 401 and retries with the new token", async () => {
    storeAdminSession(SESSION);
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(() => json(401, { error: { code: "unauthenticated", message: "expired" } }))
      .mockImplementationOnce(() => json(200, { ...SESSION, access_token: "a2", refresh_token: "r2" }))
      .mockImplementationOnce(() => json(200, { vehicles: {}, test_drives: {}, conversations: {}, documents: {} }));
    vi.stubGlobal("fetch", fetchMock);
    await adminApi.overview();
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual({ refresh_token: "r1" });
    expect(fetchMock.mock.calls[2][1].headers.Authorization).toBe("Bearer a2");
  });

  it("clears the session when refresh fails", async () => {
    storeAdminSession(SESSION);
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => json(401, { error: { code: "unauthenticated", message: "x" } })));
    await expect(adminApi.overview()).rejects.toBeInstanceOf(SessionExpiredError);
    expect(getAdminSession()).toBeNull();
  });

  it("uploads documents as multipart without forcing a JSON content type", async () => {
    storeAdminSession(SESSION);
    const fetchMock = vi.fn().mockImplementation(() => json(202, { id: "d1" }));
    vi.stubGlobal("fetch", fetchMock);
    await adminApi.uploadDocument(new File(["%PDF-1.4"], "a.pdf", { type: "application/pdf" }), "Policy");
    const init = fetchMock.mock.calls[0][1];
    expect(init.body).toBeInstanceOf(FormData);
    expect(init.headers["Content-Type"]).toBeUndefined();
  });

  it("does not call the API without a session", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    await expect(adminApi.overview()).rejects.toBeInstanceOf(SessionExpiredError);
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
