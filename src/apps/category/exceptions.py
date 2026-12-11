from src.core.exceptions import AppError, ConflictError, NotFoundError


class CategoryNotFoundError(NotFoundError):
    code, message = "category_not_found", "Category not found"


class ParentNotFoundError(NotFoundError):
    code, message = "parent_not_found", "Parent category not found"


class SlugTakenError(ConflictError):
    code, message = "slug_taken", "A category with this slug already exists"


class CategoryHasChildrenError(ConflictError):
    code, message = "category_has_children", "Delete or move the child categories first"


class CategoryCycleError(AppError):
    code, message = "category_cycle", "A category cannot be moved inside itself"
