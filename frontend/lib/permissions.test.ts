import { describe, expect, it } from "vitest";
import { hasPermission, hasAnyPermission, hasRole, isAdmin, ROLE_PERMISSIONS } from "./permissions";

const admin = { role: "ADMIN", permissions: ["dashboard.view", "users.manage", "org.manage"] };
const manager = { role: "CAMPAIGN_MANAGER", permissions: ["dashboard.view", "audience.view", "campaigns.create"] };
const commTeam = { role: "COMMUNICATION_TEAM", permissions: ["dashboard.view", "audience.view"] };

describe("permissions helpers", () => {
  it("hasPermission checks single and multiple permissions", () => {
    expect(hasPermission(admin, "users.manage")).toBe(true);
    expect(hasPermission(admin, ["dashboard.view", "users.manage"])).toBe(true);
    expect(hasPermission(admin, ["dashboard.view", "audit.view"])).toBe(false);
    expect(hasPermission(manager, "users.manage")).toBe(false);
    expect(hasPermission(null, "dashboard.view")).toBe(false);
    expect(hasPermission(undefined, "dashboard.view")).toBe(false);
  });

  it("hasAnyPermission checks at least one", () => {
    expect(hasAnyPermission(manager, ["users.manage", "audience.view"])).toBe(true);
    expect(hasAnyPermission(commTeam, ["users.manage"])).toBe(false);
  });

  it("hasRole checks single and multiple roles", () => {
    expect(hasRole(admin, "ADMIN")).toBe(true);
    expect(hasRole(manager, ["ADMIN", "CAMPAIGN_MANAGER"])).toBe(true);
    expect(hasRole(commTeam, "ADMIN")).toBe(false);
    expect(hasRole(null, "ADMIN")).toBe(false);
  });

  it("isAdmin checks the admin role", () => {
    expect(isAdmin(admin)).toBe(true);
    expect(isAdmin(manager)).toBe(false);
  });

  it("ROLE_PERMISSIONS matches the PRD matrix for dashboard.view", () => {
    expect(ROLE_PERMISSIONS.ADMIN).toContain("dashboard.view");
    expect(ROLE_PERMISSIONS.ADMIN).toContain("users.manage");
    expect(ROLE_PERMISSIONS.CAMPAIGN_MANAGER).not.toContain("users.manage");
    expect(ROLE_PERMISSIONS.COMMUNICATION_TEAM).not.toContain("users.manage");
    expect(ROLE_PERMISSIONS.COMMUNICATION_TEAM).toContain("dashboard.view");
  });
});
