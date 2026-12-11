from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.common.models import BaseModel


class Category(BaseModel):
    __tablename__ = "categories"
    __table_args__ = (
        # Trigram index: keeps ILIKE '%text%' fast on big tables.
        Index(
            "ix_categories_name_trgm",
            "name",
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"},
        ),
    )

    name: Mapped[str] = mapped_column(String(150))
    slug: Mapped[str] = mapped_column(String(170), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    image: Mapped[str | None] = mapped_column(String(255))  # path inside media/
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"), index=True
    )

    # lazy="raise" forbids hidden queries (N+1): load it with selectinload().
    children: Mapped[list["Category"]] = relationship(
        lazy="raise", passive_deletes="all", order_by="Category.name"
    )

    @property
    def image_url(self) -> str | None:
        return f"/media/{self.image}" if self.image else None
