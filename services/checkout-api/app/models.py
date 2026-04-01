from sqlalchemy import Column, String, Float, DateTime, Integer, ForeignKey
from sqlalchemy.orm import relationship
from .db import Base

class Order(Base):
    __tablename__ = "orders"

    id = Column(String, primary_key=True)
    customer_id = Column(String, nullable=False)
    merchant = Column(String, nullable=False)
    amount = Column(Float, nullable=False)
    status = Column(String, nullable=False)

    installments = relationship("Installment", back_populates="order")


class Installment(Base):
    __tablename__ = "installments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(String, ForeignKey("orders.id"))
    installment_number = Column(Integer)
    due_date = Column(DateTime)
    amount = Column(Float)

    order = relationship("Order", back_populates="installments")
