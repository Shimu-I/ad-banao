/** Public API of the profile feature: other code imports only from here. */
export { changePassword, deleteAccount, updateProfile } from "./api";
export { downloadBackup } from "./downloadBackup";
// TODO(P4-12): the bell moves here from the old folder.
export { NotificationBell } from "@/components/NotificationBell";
export { profileRoutes } from "./routes";
