from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship
from app.shared.database import Base


class UserAvailability(Base):
    __tablename__ = "user_availabilities"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    day_of_week = Column(Integer, nullable=False) # 0=Monday, 6=Sunday
    start_time = Column(String(5), nullable=False) # '20:00'
    end_time = Column(String(5), nullable=False)   # '22:00'
    notes = Column(String(100), nullable=True)     # 'College / Gym'

    user = relationship("User")
