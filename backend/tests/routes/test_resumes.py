# import pytest
# from sqlalchemy.orm import Session
#
# from db.database import pwd_context
# from admin.models import Layout
# from models import User, Role, RoleEndpoint, Resume, Endpoint
# from services.redis_cache_service import cache_service
#
#
# @pytest.fixture(autouse=True)
# def setup_test_environment(db_session: Session):
#     # Create roles if they don't exist
#     admin_role = db_session.query(Role).filter(Role.name == "admin").first()
#     if not admin_role:
#         admin_role = Role(name="admin")
#         db_session.add(admin_role)
#         db_session.commit()
#         db_session.refresh(admin_role)
#
#     user_role = db_session.query(Role).filter(Role.name == "user").first()
#     if not user_role:
#         user_role = Role(name="user")
#         db_session.add(user_role)
#         db_session.commit()
#         db_session.refresh(user_role)
#
#     # Resume-related endpoints
#     resume_endpoints = [
#         ("/api/resumes/", "GET"),
#         ("/api/resumes/", "POST"),
#         ("/api/resumes/{resume_id}", "GET"),
#         ("/api/resumes/{resume_id}", "PUT"),
#         ("/api/resumes/{resume_id}", "DELETE"),
#         ("/api/resumes/list/paginated", "GET"),
#         ("/api/resumes/download/pdf", "POST"),
#         ("/api/resumes/download/docx", "POST"),
#         ("/api/resumes/templates/layouts", "GET"),
#     ]
#
#     # Add endpoints and grant access to both admin and user roles
#     for path, method in resume_endpoints:
#         endpoint = db_session.query(Endpoint).filter_by(
#             endpoint_path=path,
#             method=method
#         ).first()
#
#         if not endpoint:
#             endpoint = Endpoint(endpoint_path=path, method=method)
#             db_session.add(endpoint)
#             db_session.commit()
#             db_session.refresh(endpoint)
#
#         # Grant access to both admin and regular user
#         for role in [admin_role, user_role]:
#             if not db_session.query(RoleEndpoint).filter_by(
#                     role_id=role.id,
#                     endpoint_id=endpoint.id
#             ).first():
#                 db_session.add(RoleEndpoint(
#                     role_id=role.id,
#                     endpoint_id=endpoint.id,
#                     allowed=True
#                 ))
#
#     db_session.commit()
#
#     # Load endpoints into Redis cache if available
#     if cache_service.is_available:
#         cache_service.load_endpoints(db_session)
#
#     yield
#
#     # Clean Redis cache after tests
#     if cache_service.is_available:
#         cache_service.redis.flushdb()
#
#
# @pytest.fixture
# def admin_role(db_session: Session) -> Role:
#     role = db_session.query(Role).filter(Role.name == "admin").first()
#     assert role, "Admin role should have been created in setup_test_environment"
#     return role
#
#
# @pytest.fixture
# def user_role(db_session: Session) -> Role:
#     role = db_session.query(Role).filter(Role.name == "user").first()
#     assert role, "User role should have been created in setup_test_environment"
#     return role
#
#
# @pytest.fixture
# def admin_user(db_session: Session, admin_role: Role) -> User:
#     user = db_session.query(User).filter(User.email == "admin@test.com").first()
#     if user:
#         db_session.expunge(user)
#         return user
#
#     user = User(
#         email="admin@test.com",
#         password=pwd_context.hash("admin123"),
#         role_id=admin_role.id
#     )
#     db_session.add(user)
#     db_session.commit()
#     db_session.refresh(user)
#     db_session.expunge(user)
#     return user
#
#
# @pytest.fixture
# def regular_user(db_session: Session, user_role: Role) -> User:
#     user = db_session.query(User).filter(User.email == "user@test.com").first()
#     if user:
#         db_session.expunge(user)
#         return user
#
#     user = User(
#         email="user@test.com",
#         password=pwd_context.hash("user123"),
#         role_id=user_role.id
#     )
#     db_session.add(user)
#     db_session.commit()
#     db_session.refresh(user)
#     db_session.expunge(user)
#     return user
#
#
# @pytest.fixture
# def auth_admin(client, admin_user: User):
#     resp = client.post("/api/auth/login", json={"email": "admin@test.com", "password": "admin123"})
#     assert resp.status_code == 200, resp.text
#     return {"Authorization": f"Bearer {resp.json()['access_token']}"}
#
#
# @pytest.fixture
# def auth_user(client, regular_user: User):
#     resp = client.post("/api/auth/login", json={"email": "user@test.com", "password": "user123"})
#     assert resp.status_code == 200, resp.text
#     return {"Authorization": f"Bearer {resp.json()['access_token']}"}
#
#
# @pytest.fixture
# def test_layout(db_session: Session, regular_user: User) -> Layout:
#     """Create a test layout owned by regular user."""
#     layout = db_session.query(Layout).filter(
#         Layout.name == "test_layout",
#         Layout.user_id == regular_user.id
#     ).first()
#     if layout:
#         db_session.expunge(layout)
#         return layout
#
#     layout = Layout(
#         name="test_layout",
#         html_content="<html><body>Test Layout</body></html>",
#         description="Test layout for testing",
#         user_id=regular_user.id
#     )
#     db_session.add(layout)
#     db_session.commit()
#     db_session.refresh(layout)
#     db_session.expunge(layout)
#     return layout
#
#
# @pytest.fixture
# def admin_layout(db_session: Session, admin_user: User) -> Layout:
#     """Create a layout owned by admin."""
#     layout = db_session.query(Layout).filter(
#         Layout.name == "admin_layout",
#         Layout.user_id == admin_user.id
#     ).first()
#     if layout:
#         db_session.expunge(layout)
#         return layout
#
#     layout = Layout(
#         name="admin_layout",
#         html_content="<html><body>Admin Layout</body></html>",
#         description="Admin layout for testing",
#         user_id=admin_user.id
#     )
#     db_session.add(layout)
#     db_session.commit()
#     db_session.refresh(layout)
#     db_session.expunge(layout)
#     return layout
#
#
# @pytest.fixture
# def user_resume(db_session: Session, regular_user: User, test_layout: Layout) -> Resume:
#     """Create a test resume owned by regular user."""
#     resume = db_session.query(Resume).filter(
#         Resume.user_id == regular_user.id,
#         Resume.title == "Test Resume"
#     ).first()
#     if resume:
#         db_session.expunge(resume)
#         return resume
#
#     resume = Resume(
#         user_id=regular_user.id,
#         title="Test Resume",
#         layout_id=test_layout.id,
#         data={"name": "Test User", "email": "user@test.com"}
#     )
#     db_session.add(resume)
#     db_session.commit()
#     db_session.refresh(resume)
#     db_session.expunge(resume)
#     return resume
#
#
# @pytest.fixture
# def admin_resume(db_session: Session, admin_user: User, admin_layout: Layout) -> Resume:
#     """Create a test resume owned by admin."""
#     resume = db_session.query(Resume).filter(
#         Resume.user_id == admin_user.id,
#         Resume.title == "Admin Resume"
#     ).first()
#     if resume:
#         db_session.expunge(resume)
#         return resume
#
#     resume = Resume(
#         user_id=admin_user.id,
#         title="Admin Resume",
#         layout_id=admin_layout.id,
#         data={"name": "Admin User", "email": "admin@test.com"}
#     )
#     db_session.add(resume)
#     db_session.commit()
#     db_session.refresh(resume)
#     db_session.expunge(resume)
#     return resume
#
#
# @pytest.mark.parametrize("method,path", [
#     ("GET", "/api/resumes/"),
#     ("GET", "/api/resumes/list/paginated"),
#     ("GET", "/api/resumes/templates/layouts"),
# ])
# def test_user_has_access_no_403(client, auth_user, method: str, path: str):
#     """Ensure regular user does NOT get 403 on allowed endpoints."""
#     response = client.request(method, path, headers=auth_user)
#
#     assert response.status_code != 403, (
#         f"RBAC ERROR: user received 403 on {method} {path}\n"
#         f"Response: {response.status_code} {response.json()}"
#     )
#
#
# def test_user_can_create_resume(client, auth_user, test_layout: Layout):
#     """Test that regular user can create a resume."""
#     resume_data = {
#         "title": "New Resume",
#         "layout_id": test_layout.id,
#         "data": {"name": "Test", "position": "Developer"}
#     }
#
#     response = client.post("/api/resumes/", headers=auth_user, json=resume_data)
#
#     assert response.status_code != 403, (
#         f"RBAC ERROR: user received 403 when creating resume\n"
#         f"Response: {response.status_code} {response.json()}"
#     )
#
#
# def test_user_can_get_own_resume(client, auth_user, user_resume: Resume):
#     """Test that user can retrieve their own resume."""
#     response = client.get(f"/api/resumes/{user_resume.id}", headers=auth_user)
#
#     assert response.status_code != 403, (
#         f"RBAC ERROR: user received 403 when accessing own resume\n"
#         f"Response: {response.status_code} {response.json()}"
#     )
#     assert response.status_code == 200
#
#
# def test_user_cannot_get_other_user_resume(client, auth_user, admin_resume: Resume):
#     """Checking that a user cannot obtain someone else's resume."""
#     response = client.get(f"/api/resumes/{admin_resume.id}", headers=auth_user)
#
#     assert response.status_code in [404, 403], (
#         f"The user should not have access to someone else's resume\n"
#         f"Expected 404 or 403, received: {response.status_code}"
#     )
#
#
# def test_user_can_update_own_resume(client, auth_user, user_resume: Resume):
#     """Test that user can update their own resume."""
#     update_data = {"title": "Updated Title"}
#
#     response = client.put(f"/api/resumes/{user_resume.id}", headers=auth_user, json=update_data)
#
#     assert response.status_code != 403, (
#         f"RBAC ERROR: user received 403 when updating own resume\n"
#         f"Response: {response.status_code} {response.json()}"
#     )
#     assert response.status_code == 200
#
#
# def test_user_cannot_update_other_user_resume(client, auth_user, admin_resume: Resume):
#     """Test that user cannot update someone else's resume."""
#     update_data = {"title": "Hacked Title"}
#
#     response = client.put(f"/api/resumes/{admin_resume.id}", headers=auth_user, json=update_data)
#
#     assert response.status_code in [404, 403], (
#         f"User should not have access to another user's resume\n"
#         f"Expected 404 or 403, got: {response.status_code}"
#     )
#
#
# def test_user_can_delete_own_resume(client, auth_user, db_session: Session, regular_user: User, test_layout: Layout):
#     """Test that user can delete their own resume."""
#     resume_to_delete = Resume(
#         user_id=regular_user.id,
#         title="Resume to Delete",
#         layout_id=test_layout.id,
#         data={"test": "data"}
#     )
#     db_session.add(resume_to_delete)
#     db_session.commit()
#     db_session.refresh(resume_to_delete)
#     resume_id = resume_to_delete.id
#
#     response = client.delete(f"/api/resumes/{resume_id}", headers=auth_user)
#
#     assert response.status_code != 403, (
#         f"RBAC ERROR: user received 403 when deleting own resume\n"
#         f"Response: {response.status_code} {response.json()}"
#     )
#     assert response.status_code == 200
#
#
# def test_user_cannot_delete_other_user_resume(client, auth_user, admin_resume: Resume):
#     """Test that user cannot delete another user's resume."""
#     response = client.delete(f"/api/resumes/{admin_resume.id}", headers=auth_user)
#
#     assert response.status_code in [404, 403], (
#         f"User should not have access to delete another user's resume\n"
#         f"Expected 404 or 403, got: {response.status_code}"
#     )
#
#
# def test_user_can_download_pdf(client, auth_user):
#     """Test PDF download functionality for authenticated user."""
#     html_data = {
#         "html_content": "<html><body><h1>Test Resume</h1></body></html>"
#     }
#
#     response = client.post("/api/resumes/download/pdf", headers=auth_user, json=html_data)
#
#     assert response.status_code != 403, (
#         f"RBAC ERROR: user received 403 when downloading PDF\n"
#         f"Response: {response.status_code}"
#     )
#
#
# def test_user_can_download_docx(client, auth_user):
#     """Test DOCX download functionality for authenticated user."""
#     html_data = {
#         "html_content": "<html><body><h1>Test Resume</h1></body></html>"
#     }
#
#     response = client.post("/api/resumes/download/docx", headers=auth_user, json=html_data)
#
#     assert response.status_code != 403, (
#         f"RBAC ERROR: user received 403 when downloading DOCX\n"
#         f"Response: {response.status_code}"
#     )
#
#
# @pytest.mark.parametrize("method,path", [
#     ("GET", "/api/resumes/"),
#     ("GET", "/api/resumes/list/paginated"),
#     ("GET", "/api/resumes/templates/layouts"),
# ])
# def test_admin_has_access_no_403(client, auth_admin, method: str, path: str):
#     """Ensure admin does NOT get 403 on resume endpoints."""
#     response = client.request(method, path, headers=auth_admin)
#
#     assert response.status_code != 403, (
#         f"RBAC ERROR: admin received 403 on {method} {path}\n"
#         f"Response: {response.status_code} {response.json()}"
#     )
#
#
# def test_unauthenticated_denied(client):
#     """Test that unauthenticated users are denied access (401)."""
#     response = client.get("/api/resumes/")
#
#     assert response.status_code == 401, (
#         f"Unauthenticated user should receive 401\n"
#         f"Got: {response.status_code}"
#     )
