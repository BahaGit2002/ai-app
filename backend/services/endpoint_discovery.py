from typing import Dict, List
from fastapi import FastAPI
from fastapi.routing import APIRoute
from sqlalchemy.orm import Session
from models.endpoint import Endpoint


class EndpointDiscovery:
    @staticmethod
    def scan_application(app: FastAPI) -> List[Dict]:
        """Scans a FastAPI application and extracts all routes"""
        endpoints = []

        for route in app.routes:
            if isinstance(route, APIRoute):
                if any(x in route.path for x in ["/openapi", "/docs", "/redoc", "/favicon"]):
                    continue

                endpoint_info = {
                    "endpoint_path": route.path,
                    "method": ",".join(list(route.methods)),
                    "description": (route.description or "").strip() or None,
                }
                endpoints.append(endpoint_info)

        return endpoints

    @staticmethod
    def initialize_endpoints_in_db(app: FastAPI, db: Session):
        """On startup: scans the application, saves endpoints, and assigns permissions"""
        endpoints = EndpointDiscovery.scan_application(app)

        for ep_info in endpoints:
            existing = db.query(Endpoint).filter_by(endpoint_path=ep_info["endpoint_path"], method=ep_info['method']).first()

            if existing:
                if ep_info["description"] and existing.description != ep_info["description"]:
                    existing.description = ep_info["description"]
                    db.commit()
            else:
                new_endpoint = Endpoint(
                    endpoint_path=ep_info["endpoint_path"],
                    method=ep_info["method"],
                    description=ep_info["description"],
                )

                db.add(new_endpoint)
                db.commit()
