from fastapi import Depends, HTTPException, status

from api.dependencies import get_current_user


def require_roles(*allowed_roles):

    def role_checker(current_user=Depends(get_current_user)):

        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to access this resource"
            )

        return current_user

    return role_checker

def require_permissions(resource: str, action: str):

    def permission_checker(current_user=Depends(get_current_user)):
        # Admins have full access
        if current_user.role in ("ADMIN"):
            return current_user

        # Only staff permissions are checked here
        if current_user.role != "STAFF":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied"
            )

        permissions = current_user.permissions or {}

        if not permissions.get(resource, {}).get(action, False):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to perform this action"
            )

        return current_user

    return permission_checker