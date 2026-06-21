from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Node
from app.schemas.node import NodeCreate, NodeUpdate, NodeResponse
from app.schemas.common import ResponseModel

router = APIRouter()


@router.get("", response_model=ResponseModel)
def get_nodes(
    node_type: Optional[str] = Query(None, description="节点类型过滤"),
    area: Optional[str] = Query(None, description="区域过滤"),
    is_active: Optional[bool] = Query(True, description="是否启用"),
    db: Session = Depends(get_db),
):
    query = db.query(Node).filter(Node.is_active == is_active)

    if node_type:
        query = query.filter(Node.node_type == node_type)
    if area:
        query = query.filter(Node.area == area)

    nodes = query.order_by(Node.area, Node.node_type, Node.name).all()
    return ResponseModel(data=[NodeResponse.model_validate(n) for n in nodes])


@router.get("/{node_id}", response_model=ResponseModel)
def get_node(node_id: int, db: Session = Depends(get_db)):
    node = db.query(Node).filter(Node.id == node_id).first()
    if not node:
        raise HTTPException(status_code=404, detail=f"Node {node_id} not found")
    return ResponseModel(data=NodeResponse.model_validate(node))


@router.post("", response_model=ResponseModel)
def create_node(node_data: NodeCreate, db: Session = Depends(get_db)):
    node = Node(**node_data.model_dump())
    db.add(node)
    db.commit()
    db.refresh(node)
    return ResponseModel(data=NodeResponse.model_validate(node), message="Node created successfully")


@router.put("/{node_id}", response_model=ResponseModel)
def update_node(node_id: int, node_data: NodeUpdate, db: Session = Depends(get_db)):
    node = db.query(Node).filter(Node.id == node_id).first()
    if not node:
        raise HTTPException(status_code=404, detail=f"Node {node_id} not found")

    update_data = node_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(node, key, value)

    db.commit()
    db.refresh(node)
    return ResponseModel(data=NodeResponse.model_validate(node), message="Node updated successfully")


@router.delete("/{node_id}", response_model=ResponseModel)
def delete_node(node_id: int, db: Session = Depends(get_db)):
    node = db.query(Node).filter(Node.id == node_id).first()
    if not node:
        raise HTTPException(status_code=404, detail=f"Node {node_id} not found")

    node.is_active = False
    db.commit()
    return ResponseModel(message="Node deactivated successfully")
