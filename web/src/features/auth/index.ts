/** Public API of the auth feature: other code imports only from here. */
export { AccountMenu, type AccountMenuProps } from "./components/AccountMenu";
export { VerifiedNotice } from "./components/VerifiedNotice";
export { guards, redirectOldLinks } from "./guards";
export { authRoutes } from "./routes";
export { forgetMe, knownUser, logout, me, meQuery, updateUser, type User } from "./session";
export { installSessionWatch } from "./watchSession";
