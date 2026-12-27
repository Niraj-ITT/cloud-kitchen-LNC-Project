export function canAccess(role, allowedRoles) {
  if (!role || !Array.isArray(allowedRoles)) {
    return false;
  }
  return allowedRoles.includes(role);
}
