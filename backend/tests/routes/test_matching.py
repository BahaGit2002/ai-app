# import pytest
# from unittest.mock import patch
# from sqlalchemy.orm import Session
#
# from admin.models import Layout
# from models import (
#     User, RoleEndpoint, Role, Endpoint, Matching, Resume,
#     Vacancy,
# )
# from db.database import pwd_context
# from models.vacancy import VacancySourceType
# from services.redis_cache_service import cache_service
#
#
# @pytest.fixture(autouse=True)
# def setup_test_environment(db_session: Session):
#     """Setup test environment with roles and endpoints for matching."""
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
#     matching_endpoints = [
#         ("/api/match/analyze", "POST"),
#         ("/api/match/", "POST"),
#         ("/api/match/review/analyze", "POST"),
#         ("/api/match/review/{match_id}", "POST"),
#         ("/api/match/resume/{match_id}", "GET"),
#         ("/api/match/{match_id}", "GET"),
#         ("/api/match/review/hallucination-check/analyze", "POST"),
#         ("/api/match/review/{match_id}/hallucination-check", "POST"),
#     ]
#
#     for path, method in matching_endpoints:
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
#         for role in [admin_role, user_role]:
#             if not db_session.query(RoleEndpoint).filter_by(
#                     role_id=role.id,
#                     endpoint_id=endpoint.id
#             ).first():
#                 db_session.add(
#                     RoleEndpoint(
#                         role_id=role.id,
#                         endpoint_id=endpoint.id,
#                         allowed=True
#                     )
#                 )
#
#     db_session.commit()
#
#     if cache_service.is_available:
#         cache_service.load_endpoints(db_session)
#
#     yield
#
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
#     user = db_session.query(User).filter(
#         User.email == "admin@test.com"
#     ).first()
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
# def another_user(db_session: Session, user_role: Role) -> User:
#     """Another user to test access control."""
#     user = db_session.query(User).filter(
#         User.email == "another@test.com"
#     ).first()
#     if user:
#         db_session.expunge(user)
#         return user
#
#     user = User(
#         email="another@test.com",
#         password=pwd_context.hash("another123"),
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
#     resp = client.post(
#         "/api/auth/login",
#         json={"email": "admin@test.com", "password": "admin123"}
#     )
#     assert resp.status_code == 200, resp.text
#     return {"Authorization": f"Bearer {resp.json()['access_token']}"}
#
#
# @pytest.fixture
# def auth_user(client, regular_user: User):
#     resp = client.post(
#         "/api/auth/login",
#         json={"email": "user@test.com", "password": "user123"}
#     )
#     assert resp.status_code == 200, resp.text
#     return {"Authorization": f"Bearer {resp.json()['access_token']}"}
#
#
# @pytest.fixture
# def auth_another_user(client, another_user: User):
#     resp = client.post(
#         "/api/auth/login", json={
#             "email": "another@test.com", "password": "another123"
#         }
#     )
#     assert resp.status_code == 200, resp.text
#     return {"Authorization": f"Bearer {resp.json()['access_token']}"}
#
#
# @pytest.fixture
# def sample_resume_data():
#     """Sample resume data for testing."""
#     return {
#         "personal_info": {
#             "name": "John Doe",
#             "email": "john@example.com"
#         },
#         "skills": {
#             "items": [
#                 {"name": "Python", "level": "Expert"},
#                 {"name": "FastAPI", "level": "Advanced"},
#                 {"name": "PostgreSQL", "level": "Intermediate"},
#                 {"name": "Docker", "level": "Intermediate"}
#             ]
#         },
#         "experience": [
#             {
#                 "position": "Senior Backend Developer",
#                 "company": "Tech Corp",
#                 "description": "Developed REST APIs using Python and FastAPI. Worked with PostgreSQL databases and Docker containers."
#             },
#             {
#                 "position": "Backend Developer",
#                 "company": "StartUp Inc",
#                 "description": "Built microservices architecture using Python. Implemented CI/CD pipelines."
#             }
#         ]
#     }
#
#
# @pytest.fixture
# def sample_vacancy_data():
#     """Sample vacancy data for testing."""
#     return {
#         "parsed_data": {
#             "position": "Senior Python Developer",
#             "requirements": [
#                 "Python",
#                 "FastAPI",
#                 "PostgreSQL",
#                 "Redis",
#                 "Microservices"
#             ],
#             "skills": [
#                 "Docker",
#                 "Kubernetes",
#                 "AWS",
#                 "CI/CD"
#             ]
#         }
#     }
#
#
# @pytest.fixture
# def sample_match_data():
#     """Sample match analysis data."""
#     return {
#         "vacancy_position": "Senior Python Developer",
#         "summary": {
#             "matching_score": 0.65,
#             "experience_score": 75.0,
#             "final_score": 0.69,
#             "decision": "consider_with_adaptation",
#             "skills_fit_percent": 65.0,
#             "strengths": ["Python", "FastAPI", "PostgreSQL"],
#             "weaknesses": ["Redis", "Microservices"]
#         },
#         "detailed_matching": {
#             "normalized_must_have": ["Python", "FastAPI", "PostgreSQL",
#                                      "Redis", "Microservices"],
#             "matched_must": ["Python", "FastAPI", "PostgreSQL"],
#             "missing_must": ["Redis", "Microservices"]
#         }
#     }
#
#
# @pytest.fixture
# def sample_layout(db_session, regular_user):
#     layout = Layout(
#         name="Test Layout",
#         description="Test layout desc",
#         html_content="<html></html>",
#         user_id=regular_user.id
#     )
#     db_session.add(layout)
#     db_session.commit()
#     db_session.refresh(layout)
#     return layout
#
#
# @pytest.fixture
# def sample_resume_entity(
#     db_session: Session, regular_user: User, sample_layout: Layout
# ) -> Resume:
#     """Create a sample resume entity in the database."""
#     resume = Resume(
#         title="Test Resume",
#         user_id=regular_user.id,
#         layout_id=sample_layout.id,
#         data={
#             "personal_info": {"name": "John Doe"},
#             "skills": {"items": [{"name": "Python"}]}
#         }
#     )
#     db_session.add(resume)
#     db_session.commit()
#     db_session.refresh(resume)
#     return resume
#
#
# @pytest.fixture
# def sample_vacancy_entity(db_session, regular_user):
#     vacancy = Vacancy(
#         title="Backend Developer",
#         description="FastAPI developer needed",
#         source_type=VacancySourceType.TEXT,
#         original_content="We need Python developer with FastAPI experience",
#         user_id=regular_user.id,
#         processed_data={
#             "parsed_data": {
#                 "parsed_data": {
#                     "skills": ["Python", "FastAPI", "Redis"],
#                     "experience": 3
#                 }
#             }
#         }
#     )
#
#     db_session.add(vacancy)
#     db_session.commit()
#     db_session.refresh(vacancy)
#
#     return vacancy
#
#
# @pytest.fixture
# def sample_matching(
#     db_session, regular_user, sample_resume_entity, sample_vacancy_entity
# ):
#     matching = Matching(
#         user_id=regular_user.id,
#         resume_id=sample_resume_entity.id,
#         vacancy_id=sample_vacancy_entity.id,
#         skills_match_count=2,
#         resume_vacancy_match_count=2,
#         final_score=0.69,
#         match_data={
#             "summary": {
#                 "final_score": 0.69,
#                 "decision": "consider_with_adaptation"
#             },
#             "detailed_matching": {
#                 "matched_skills": [{"name": "Python", "score": 0.9}],
#                 "matched_must": [{"requirement": "FastAPI", "score": 0.8}]
#             }
#         },
#     )
#     db_session.add(matching)
#     db_session.commit()
#     db_session.refresh(matching)
#     return matching
#
#
# @pytest.fixture
# def mock_matching_result():
#     """Mock result from MatchingService.perform_skills_matching."""
#     return {
#         "normalized_must_have": ["Python", "FastAPI", "PostgreSQL", "Redis",
#                                  "Microservices"],
#         "normalized_nice_to_have": ["Docker", "Kubernetes", "AWS", "CI/CD"],
#         "normalized_resume_skills": ["python", "fastapi", "postgresql",
#                                      "docker"],
#         "matched_must": ["Python", "FastAPI", "PostgreSQL"],
#         "missing_must": ["Redis", "Microservices"],
#         "matched_nice": ["Docker"],
#         "missing_nice": ["Kubernetes", "AWS", "CI/CD"]
#     }
#
#
# @pytest.fixture
# def mock_experience_relevance():
#     """Mock result from MatchingService.evaluate_experience_relevance."""
#     return {
#         "relevance_score": 75,
#         "explanation": "Strong experience with required technologies"
#     }
#
#
# @pytest.fixture
# def mock_adapted_resume():
#     """Mock adapted resume from AI."""
#     return {
#         "personal_info": {
#             "name": "John Doe",
#             "email": "john@example.com"
#         },
#         "skills": {
#             "items": [
#                 {"name": "Python", "level": "Expert"},
#                 {"name": "FastAPI", "level": "Advanced"},
#                 {"name": "Redis", "level": "Intermediate"}
#             ]
#         }
#     }
#
#
# class TestMatchingAnalyze:
#     """Tests for POST /api/match/analyze endpoint."""
#
#     @patch('services.matching_service.MatchingService.perform_skills_matching')
#     @patch(
#         'services.matching_service.MatchingService.evaluate_experience_relevance'
#     )
#     def test_analyze_successful_match(
#         self,
#         mock_experience,
#         mock_skills_matching,
#         client,
#         auth_user,
#         sample_resume_data,
#         sample_vacancy_data,
#         mock_matching_result,
#         mock_experience_relevance
#     ):
#         """Test successful resume-vacancy matching analysis."""
#         mock_skills_matching.return_value = mock_matching_result
#         mock_experience.return_value = mock_experience_relevance
#
#         payload = {
#             "resume_data": sample_resume_data,
#             "vacancy_data": sample_vacancy_data
#         }
#
#         response = client.post(
#             "/api/match/analyze",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 200
#         data = response.json()
#
#         # Check response structure
#         assert "vacancy_position" in data
#         assert data["vacancy_position"] == "Senior Python Developer"
#
#         assert "summary" in data
#         summary = data["summary"]
#         assert "final_score" in summary
#         assert "decision" in summary
#         assert "skills_fit_percent" in summary
#         assert "strengths" in summary
#         assert "weaknesses" in summary
#
#         assert "detailed_matching" in data
#         assert "recommendations" in data
#
#     def test_analyze_unauthorized(
#         self,
#         client,
#         sample_resume_data,
#         sample_vacancy_data
#     ):
#         """Test analyze endpoint without authentication."""
#         payload = {
#             "resume_data": sample_resume_data,
#             "vacancy_data": sample_vacancy_data
#         }
#
#         response = client.post(
#             "/api/match/analyze",
#             json=payload
#         )
#
#         assert response.status_code == 401
#
#
# class TestSaveMatching:
#     """Tests for POST /api/match/ endpoint."""
#
#     def test_save_matching_success(
#         self,
#         client,
#         auth_user,
#         db_session,
#         sample_resume_entity,
#         sample_vacancy_entity,
#         sample_match_data
#     ):
#         """Test successfully saving matching results."""
#         payload = {
#             "resume_id": sample_resume_entity.id,
#             "vacancy_id": sample_vacancy_entity.id,
#             "report": sample_match_data
#         }
#
#         response = client.post(
#             "/api/match/",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 201
#         data = response.json()
#         assert "matching_id" in data
#         assert "final_score" in data
#         assert "decision" in data
#         assert data["final_score"] == 0.69
#         assert data["decision"] == "consider_with_adaptation"
#
#     def test_save_matching_invalid_report_structure(
#         self,
#         client,
#         auth_user,
#         sample_resume_entity,
#         sample_vacancy_entity
#     ):
#         """Test saving matching with invalid report structure."""
#         payload = {
#             "resume_id": sample_resume_entity.id,
#             "vacancy_id": sample_vacancy_entity.id,
#             "report": {
#                 "invalid": "structure"
#             }
#         }
#
#         response = client.post(
#             "/api/match/",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 400
#         assert "Invalid report structure" in response.json()["detail"]
#
#     def test_save_matching_missing_detailed_matching(
#         self,
#         client,
#         auth_user,
#         sample_resume_entity,
#         sample_vacancy_entity
#     ):
#         """Test saving matching without detailed_matching in report."""
#         payload = {
#             "resume_id": sample_resume_entity.id,
#             "vacancy_id": sample_vacancy_entity.id,
#             "report": {
#                 "summary": {"final_score": 0.75}
#             }
#         }
#
#         response = client.post(
#             "/api/match/",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 400
#
#     def test_save_matching_missing_summary(
#         self,
#         client,
#         auth_user,
#         sample_resume_entity,
#         sample_vacancy_entity
#     ):
#         """Test saving matching without summary in report."""
#         payload = {
#             "resume_id": sample_resume_entity.id,
#             "vacancy_id": sample_vacancy_entity.id,
#             "report": {
#                 "detailed_matching": {"matched_must": []}
#             }
#         }
#
#         response = client.post(
#             "/api/match/",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 400
#
#     def test_save_matching_unauthorized(
#         self,
#         client,
#         sample_resume_entity,
#         sample_vacancy_entity,
#         sample_match_data
#     ):
#         """Test saving matching without authentication."""
#         payload = {
#             "resume_id": sample_resume_entity.id,
#             "vacancy_id": sample_vacancy_entity.id,
#             "report": sample_match_data
#         }
#
#         response = client.post(
#             "/api/match/",
#             json=payload
#         )
#
#         assert response.status_code == 401
#
#
# class TestAIAdaptResumeAnalyze:
#     """Tests for POST /api/match/review/analyze endpoint."""
#
#     @patch(
#         'services.matching_service.MatchingService.adapt_resume_with_matching'
#     )
#     def test_adapt_resume_success(
#         self,
#         mock_adapt,
#         client,
#         auth_user,
#         sample_resume_data,
#         sample_vacancy_data,
#         sample_match_data,
#         mock_adapted_resume
#     ):
#         """Test successful AI resume adaptation."""
#         mock_adapt.return_value = mock_adapted_resume
#
#         payload = {
#             "resume_data": sample_resume_data,
#             "vacancy_data": sample_vacancy_data,
#             "match_data": sample_match_data
#         }
#
#         response = client.post(
#             "/api/match/review/analyze",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 200
#         data = response.json()
#         assert "review_data" in data
#         assert data["review_data"]["personal_info"]["name"] == "John Doe"
#
#     def test_adapt_resume_missing_resume_data(
#         self,
#         client,
#         auth_user,
#         sample_vacancy_data,
#         sample_match_data
#     ):
#         """Test adaptation without resume data."""
#         payload = {
#             "vacancy_data": sample_vacancy_data,
#             "match_data": sample_match_data
#         }
#
#         response = client.post(
#             "/api/match/review/analyze",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 422
#
#     def test_adapt_resume_missing_vacancy_data(
#         self,
#         client,
#         auth_user,
#         sample_resume_data,
#         sample_match_data
#     ):
#         """Test adaptation without vacancy data."""
#         payload = {
#             "resume_data": sample_resume_data,
#             "match_data": sample_match_data
#         }
#
#         response = client.post(
#             "/api/match/review/analyze",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 422
#
#     def test_adapt_resume_missing_match_data(
#         self,
#         client,
#         auth_user,
#         sample_resume_data,
#         sample_vacancy_data
#     ):
#         """Test adaptation without match data."""
#         payload = {
#             "resume_data": sample_resume_data,
#             "vacancy_data": sample_vacancy_data
#         }
#
#         response = client.post(
#             "/api/match/review/analyze",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 422
#
#     def test_adapt_resume_unauthorized(
#         self,
#         client,
#         sample_resume_data,
#         sample_vacancy_data,
#         sample_match_data
#     ):
#         """Test adaptation without authentication."""
#         payload = {
#             "resume_data": sample_resume_data,
#             "vacancy_data": sample_vacancy_data,
#             "match_data": sample_match_data
#         }
#
#         response = client.post(
#             "/api/match/review/analyze",
#             json=payload
#         )
#
#         assert response.status_code == 401
#
#     @patch(
#         'services.matching_service.MatchingService.adapt_resume_with_matching'
#     )
#     def test_adapt_resume_service_error(
#         self,
#         mock_adapt,
#         client,
#         auth_user,
#         sample_resume_data,
#         sample_vacancy_data,
#         sample_match_data
#     ):
#         """Test adaptation when service raises an error."""
#         mock_adapt.side_effect = Exception("AI service error")
#
#         payload = {
#             "resume_data": sample_resume_data,
#             "vacancy_data": sample_vacancy_data,
#             "match_data": sample_match_data
#         }
#
#         response = client.post(
#             "/api/match/review/analyze",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 500
#
#
# class TestSaveAdaptedResume:
#     """Tests for POST /api/match/review/{match_id} endpoint."""
#
#     def test_save_adapted_resume_success(
#         self,
#         client,
#         auth_user,
#         sample_matching,
#         mock_adapted_resume
#     ):
#         """Test successfully saving adapted resume."""
#         payload = {
#             "review_data": mock_adapted_resume
#         }
#
#         response = client.post(
#             f"/api/match/review/{sample_matching.id}",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 200
#         data = response.json()
#         assert "match_id" in data
#         assert "saved" in data
#         assert data["saved"] is True
#         assert data["match_id"] == sample_matching.id
#
#     def test_save_adapted_resume_matching_not_found(
#         self,
#         client,
#         auth_user,
#         mock_adapted_resume
#     ):
#         """Test saving to non-existent matching."""
#         payload = {
#             "review_data": mock_adapted_resume
#         }
#
#         response = client.post(
#             "/api/match/review/99999",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 404
#         assert "Matching not found" in response.json()["detail"]
#
#     def test_save_adapted_resume_missing_data(
#         self,
#         client,
#         auth_user,
#         sample_matching
#     ):
#         """Test saving without adapted_resume data."""
#         payload = {}
#
#         response = client.post(
#             f"/api/match/review/{sample_matching.id}",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 422
#
#     def test_save_adapted_resume_unauthorized(
#         self,
#         client,
#         sample_matching,
#         mock_adapted_resume
#     ):
#         """Test saving without authentication."""
#         payload = {
#             "adapted_resume": mock_adapted_resume
#         }
#
#         response = client.post(
#             f"/api/match/review/{sample_matching.id}",
#             json=payload
#         )
#
#         assert response.status_code == 401
#
#
# class TestGetMatchResume:
#     """Tests for GET /api/match/resume/{match_id} endpoint."""
#
#     @patch('services.matching_service.MatchingService.adapt_resume_with_ai')
#     def test_get_match_resume_success(
#         self,
#         mock_adapt,
#         client,
#         auth_user,
#         sample_matching,
#         mock_adapted_resume
#     ):
#         """Test successfully getting adapted resume for a match."""
#         mock_adapt.return_value = mock_adapted_resume
#
#         response = client.get(
#             f"/api/match/resume/{sample_matching.id}",
#             headers=auth_user
#         )
#
#         assert response.status_code == 200
#         data = response.json()
#         assert "match_id" in data
#         assert "resume" in data
#         assert data["match_id"] == sample_matching.id
#         assert data["resume"]["personal_info"]["name"] == "John Doe"
#
#     def test_get_match_resume_not_found(
#         self,
#         client,
#         auth_user
#     ):
#         """Test getting resume for non-existent matching."""
#         response = client.get(
#             "/api/match/resume/99999",
#             headers=auth_user
#         )
#
#         assert response.status_code == 404
#         assert "Matching not found" in response.json()["detail"]
#
#     def test_get_match_resume_unauthorized(
#         self,
#         client,
#         sample_matching
#     ):
#         """Test getting resume without authentication."""
#         response = client.get(
#             f"/api/match/resume/{sample_matching.id}"
#         )
#
#         assert response.status_code == 401
#
#     @patch('services.matching_service.MatchingService.adapt_resume_with_ai')
#     def test_get_match_resume_updates_matching(
#         self,
#         mock_adapt,
#         client,
#         auth_user,
#         sample_matching,
#         mock_adapted_resume,
#         db_session
#     ):
#         """Test that getting match resume updates the matching entity."""
#         mock_adapt.return_value = mock_adapted_resume
#
#         response = client.get(
#             f"/api/match/resume/{sample_matching.id}",
#             headers=auth_user
#         )
#
#         assert response.status_code == 200
#
#         updated_matching = db_session.get(Matching, sample_matching.id)
#
#         assert updated_matching.adapted_resume_data is not None
#         assert updated_matching.adapted_resume_data["personal_info"][
#                    "name"] == "John Doe"
#
#
# class TestGetMatch:
#     """Tests for GET /api/match/{match_id} endpoint."""
#
#     def test_get_match_success(
#         self,
#         client,
#         auth_user,
#         sample_matching
#     ):
#         """Test successfully getting matching details."""
#         response = client.get(
#             f"/api/match/{sample_matching.id}",
#             headers=auth_user
#         )
#
#         assert response.status_code == 200
#         data = response.json()
#         assert data["id"] == sample_matching.id
#         assert data["user_id"] == sample_matching.user_id
#         assert data["resume_id"] == sample_matching.resume_id
#         assert data["vacancy_id"] == sample_matching.vacancy_id
#
#     def test_get_match_not_found(
#         self,
#         client,
#         auth_user
#     ):
#         """Test getting non-existent matching."""
#         response = client.get(
#             "/api/match/99999",
#             headers=auth_user
#         )
#
#         assert response.status_code == 404
#         assert "Matching not found" in response.json()["detail"]
#
#     def test_get_match_unauthorized(
#         self,
#         client,
#         sample_matching
#     ):
#         """Test getting matching without authentication."""
#         response = client.get(
#             f"/api/match/{sample_matching.id}"
#         )
#
#         assert response.status_code == 401
#
#
# class TestHallucinationCheckAnalyze:
#     """Tests for POST /api/match/review/hallucination-check/analyze endpoint."""
#
#     @patch(
#         'services.hallucination_check_service.HallucinationCheckService.audit_ai_output'
#     )
#     def test_hallucination_check_no_hallucinations(
#         self,
#         mock_audit,
#         client,
#         auth_user,
#         sample_resume_data,
#         mock_adapted_resume
#     ):
#         """Test hallucination check when no hallucinations detected."""
#         mock_audit.return_value = {
#             "has_hallucinations": False,
#             "hallucinated_items": [],
#             "cleaned_resume": mock_adapted_resume
#         }
#
#         payload = {
#             "adapted_resume": mock_adapted_resume,
#             "resume_data": sample_resume_data
#         }
#
#         response = client.post(
#             "/api/match/review/hallucination-check/analyze",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 200
#         data = response.json()
#         assert data["has_hallucinations"] is False
#         assert data["confidence_score"] == 1.0
#         assert len(data["flagged_items"]) == 0
#         assert "cleaned_resume" in data
#
#     @patch(
#         'services.hallucination_check_service.HallucinationCheckService.audit_ai_output'
#     )
#     def test_hallucination_check_with_hallucinations(
#         self,
#         mock_audit,
#         client,
#         auth_user,
#         sample_resume_data,
#         mock_adapted_resume
#     ):
#         """Test hallucination check when hallucinations are detected."""
#         hallucinated_items = [
#             {
#                 "field": "skills", "value": "Kubernetes",
#                 "reason": "Not in original resume"
#             }
#         ]
#
#         cleaned_resume = mock_adapted_resume.copy()
#         cleaned_resume["skills"]["items"] = [
#             item for item in cleaned_resume["skills"]["items"]
#             if item["name"] != "Kubernetes"
#         ]
#
#         mock_audit.return_value = {
#             "has_hallucinations": True,
#             "hallucinated_items": hallucinated_items,
#             "cleaned_resume": cleaned_resume
#         }
#
#         payload = {
#             "adapted_resume": mock_adapted_resume,
#             "resume_data": sample_resume_data
#         }
#
#         response = client.post(
#             "/api/match/review/hallucination-check/analyze",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 200
#         data = response.json()
#         assert data["has_hallucinations"] is True
#         assert len(data["flagged_items"]) > 0
#         assert data["confidence_score"] < 1.0
#         assert "cleaned_resume" in data
#
#     def test_hallucination_check_missing_adapted_resume(
#         self,
#         client,
#         auth_user,
#         sample_resume_data
#     ):
#         """Test hallucination check without adapted resume."""
#         payload = {
#             "resume_data": sample_resume_data
#         }
#
#         response = client.post(
#             "/api/match/review/hallucination-check/analyze",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 422
#
#     def test_hallucination_check_missing_original_resume(
#         self,
#         client,
#         auth_user,
#         mock_adapted_resume
#     ):
#         """Test hallucination check without original resume."""
#         payload = {
#             "adapted_resume": mock_adapted_resume
#         }
#
#         response = client.post(
#             "/api/match/review/hallucination-check/analyze",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 422
#
#     def test_hallucination_check_unauthorized(
#         self,
#         client,
#         sample_resume_data,
#         mock_adapted_resume
#     ):
#         """Test hallucination check without authentication."""
#         payload = {
#             "adapted_resume": mock_adapted_resume,
#             "resume_data": sample_resume_data
#         }
#
#         response = client.post(
#             "/api/match/review/hallucination-check/analyze",
#             json=payload
#         )
#
#         assert response.status_code == 401
#
#     @patch(
#         'services.hallucination_check_service.HallucinationCheckService.audit_ai_output'
#     )
#     def test_hallucination_check_confidence_score_calculation(
#         self,
#         mock_audit,
#         client,
#         auth_user,
#         sample_resume_data
#     ):
#         """Test confidence score calculation based on hallucination count."""
#         adapted_resume = {
#             "skills": {
#                 "items": [
#                     {"name": "Python"},
#                     {"name": "JavaScript"},
#                     {"name": "Kubernetes"},
#                     {"name": "AWS"}
#                 ]
#             }
#         }
#
#         mock_audit.return_value = {
#             "has_hallucinations": True,
#             "hallucinated_items": [
#                 {"field": "skills", "value": "Kubernetes"},
#                 {"field": "skills", "value": "AWS"}
#             ],
#             "cleaned_resume": adapted_resume
#         }
#
#         payload = {
#             "adapted_resume": adapted_resume,
#             "resume_data": sample_resume_data
#         }
#
#         response = client.post(
#             "/api/match/review/hallucination-check/analyze",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 200
#         data = response.json()
#
#         assert data["confidence_score"] == -1.0
#
#
# class TestSaveCleanedResume:
#     """Tests for POST /api/match/review/{match_id}/hallucination-check endpoint."""
#
#     def test_save_cleaned_resume_success(
#         self,
#         client,
#         auth_user,
#         sample_matching,
#         mock_adapted_resume
#     ):
#         """Test successfully saving cleaned resume."""
#         payload = {
#             "cleaned_resume": mock_adapted_resume
#         }
#
#         response = client.post(
#             f"/api/match/review/{sample_matching.id}/hallucination-check",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 200
#         data = response.json()
#         assert "match_id" in data
#         assert "saved" in data
#         assert data["saved"] is True
#         assert data["match_id"] == sample_matching.id
#
#     def test_save_cleaned_resume_matching_not_found(
#         self,
#         client,
#         auth_user,
#         mock_adapted_resume
#     ):
#         """Test saving to non-existent matching."""
#         payload = {
#             "cleaned_resume": mock_adapted_resume
#         }
#
#         response = client.post(
#             "/api/match/review/99999/hallucination-check",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 404
#         assert "Matching not found" in response.json()["detail"]
#
#     def test_save_cleaned_resume_no_data(
#         self,
#         client,
#         auth_user,
#         sample_matching
#     ):
#         """Test saving without cleaned resume data."""
#         payload = {}
#
#         response = client.post(
#             f"/api/match/review/{sample_matching.id}/hallucination-check",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 422
#
#     def test_save_cleaned_resume_unauthorized(
#         self,
#         client,
#         sample_matching,
#         mock_adapted_resume
#     ):
#         """Test saving without authentication."""
#         payload = {
#             "cleaned_resume": mock_adapted_resume
#         }
#
#         response = client.post(
#             f"/api/match/review/{sample_matching.id}/hallucination-check",
#             json=payload
#         )
#
#         assert response.status_code == 401
#
#     def test_save_cleaned_resume_updates_review_data(
#         self,
#         client,
#         auth_user,
#         sample_matching,
#         mock_adapted_resume,
#         db_session
#     ):
#         """Test that saving cleaned resume updates review_data field."""
#         payload = {
#             "cleaned_resume": mock_adapted_resume
#         }
#
#         response = client.post(
#             f"/api/match/review/{sample_matching.id}/hallucination-check",
#             json=payload,
#             headers=auth_user
#         )
#
#         assert response.status_code == 200
#
#         refreshed_matching = db_session.get(Matching, sample_matching.id)
#
#         assert refreshed_matching.review_data is not None
#         assert refreshed_matching.review_data == mock_adapted_resume
