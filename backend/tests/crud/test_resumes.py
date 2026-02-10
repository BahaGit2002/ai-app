# import pytest
# from fastapi import HTTPException
# from sqlalchemy.exc import IntegrityError
# from sqlalchemy.orm import Session
#
# from models import Resume, Role, User
# from admin.models import Layout
# from schemas import ResumeCreate, ResumeUpdate
# from crud.resumes import (
#     get_resume,
#     get_all_resumes,
#     delete_resume,
#     create_resume,
#     update_resume,
# )
# from db.database import pwd_context
#
#
# @pytest.fixture
# def user_role(db_session: Session) -> Role:
#     role = Role(name="user")
#     db_session.add(role)
#     db_session.commit()
#     db_session.refresh(role)
#     return role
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
# def other_user(db_session: Session, user_role: Role) -> User:
#     user = User(
#         email="other@test.com",
#         password=pwd_context.hash("pass123"),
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
# def layout(db_session: Session, regular_user: User) -> Layout:
#     layout = Layout(id=1, name="classic", html_content="{}", user_id=regular_user.id)
#     db_session.add(layout)
#     db_session.commit()
#     db_session.refresh(layout)
#     return layout
#
#
# @pytest.fixture
# def resume(db_session: Session, regular_user: User, layout: Layout) -> Resume:
#     resume = Resume(
#         user_id=regular_user.id,
#         title="My First Resume",
#         layout_id=layout.id,
#         data={"personal": {"name": "John"}}
#     )
#     db_session.add(resume)
#     db_session.commit()
#     db_session.refresh(resume)
#     return resume
#
#
# @pytest.mark.parametrize(
#     "title, layout_exists, expected_status",
#     [
#         ("My Resume", True, 200),
#         ("Bad Resume", False, 400),
#     ]
# )
# def test_create_resume_layout_validation(
#     db_session: Session,
#     regular_user: User,
#     layout: Layout,
#     title: str,
#     layout_exists: bool,
#     expected_status: int
# ):
#     layout_id = layout.id if layout_exists else 999
#
#     resume_data = ResumeCreate(
#         title=title,
#         layout_id=layout_id,
#         data={"some": "json"}
#     )
#
#     if expected_status == 200:
#         result = create_resume(db=db_session, resume_data=resume_data, user_id=regular_user.id)
#         assert result.title == title
#         assert result.user_id == regular_user.id
#         assert result.layout_id == layout_id
#         assert result.data == {"some": "json"}
#     else:
#         with pytest.raises(HTTPException) as exc:
#             create_resume(db=db_session, resume_data=resume_data, user_id=regular_user.id)
#         assert exc.value.status_code == 400
#         assert exc.value.detail == "Layout not found"
#
#
# def test_create_resume_duplicate_fails(db_session: Session, regular_user: User, layout: Layout, monkeypatch):
#     create_resume(
#         db=db_session,
#         resume_data=ResumeCreate(title="First", layout_id=layout.id, data={}),
#         user_id=regular_user.id
#     )
#
#     def fake_commit():
#         raise IntegrityError("stmt", None, Exception("UNIQUE constraint failed"))
#
#     monkeypatch.setattr(db_session, "commit", fake_commit)
#
#     with pytest.raises(HTTPException) as exc:
#         create_resume(
#             db=db_session,
#             resume_data=ResumeCreate(title="Second", layout_id=layout.id, data={}),
#             user_id=regular_user.id
#         )
#     assert exc.value.status_code == 400
#     assert exc.value.detail == "User already has a resume"
#
#
# def test_get_resume_success(db_session: Session, resume: Resume, regular_user: User):
#     found = get_resume(db=db_session, resume_id=resume.id, user_id=regular_user.id)
#     assert found.id == resume.id
#     assert found.title == resume.title
#     assert found.user_id == regular_user.id
#
#
# def test_get_resume_not_found(db_session: Session, regular_user: User):
#     with pytest.raises(HTTPException) as exc:
#         get_resume(db=db_session, resume_id=9999, user_id=regular_user.id)
#     assert exc.value.status_code == 404
#     assert exc.value.detail == "Резюме не найдено"
#
#
# def test_get_resume_wrong_user_forbidden(db_session: Session, resume: Resume, other_user: User):
#     with pytest.raises(HTTPException) as exc:
#         get_resume(db=db_session, resume_id=resume.id, user_id=other_user.id)
#     assert exc.value.status_code == 404  # намеренно 404, а не 403 — защита от перечисления
#     assert exc.value.detail == "Резюме не найдено"
#
#
# def test_get_resume_without_user_id_allows_any(db_session: Session, resume: Resume):
#     found = get_resume(db=db_session, resume_id=resume.id, user_id=None)
#     assert found.id == resume.id
#
#
# def test_get_all_resumes_returns_all(db_session: Session, resume: Resume, regular_user: User, other_user: User):
#     other_layout = Layout(id=2, name="modern", html_content="{}", user_id=other_user.id)
#     db_session.add(other_layout)
#     db_session.commit()
#
#     other_resume = Resume(
#         user_id=other_user.id,
#         title="Other Resume",
#         layout_id=other_layout.id,
#         data={}
#     )
#     db_session.add(other_resume)
#     db_session.commit()
#
#     all_resumes = get_all_resumes(db=db_session)
#     assert len(all_resumes) >= 2
#     assert any(r.id == resume.id for r in all_resumes)
#     assert any(r.id == other_resume.id for r in all_resumes)
#
#
# def test_delete_resume_success(db_session: Session, resume: Resume):
#     result = delete_resume(db=db_session, resume_id=resume.id)
#     assert result == "Resume deleted"
#
#     with pytest.raises(HTTPException):
#         get_resume(db=db_session, resume_id=resume.id, user_id=None)
#
#
# def test_delete_resume_not_found(db_session: Session):
#     with pytest.raises(HTTPException) as exc:
#         delete_resume(db=db_session, resume_id=9999)
#     assert exc.value.status_code == 404
#     assert exc.value.detail == "Resume not found"
#
#
# def test_update_resume_full_success(db_session: Session, resume: Resume, regular_user: User):
#     new_layout = Layout(id=2, name="modern", html_content="<div></div>", user_id=regular_user.id)
#     db_session.add(new_layout)
#     db_session.commit()
#
#     update_data = ResumeUpdate(
#         title="Updated Title",
#         layout_id=new_layout.id,
#         data={"updated": "yes"}
#     )
#
#     result = update_resume(db=db_session, resume=resume, request=update_data)
#     assert result == {"message": "Резюме успешно обновлено"}
#
#     db_session.refresh(resume)
#     assert resume.title == "Updated Title"
#     assert resume.layout_id == new_layout.id
#     assert resume.data == {"updated": "yes"}
#
#
# def test_update_resume_partial_only_title(db_session: Session, resume: Resume):
#     old_layout_id = resume.layout_id
#     old_data = resume.data
#
#     update_data = ResumeUpdate(title="Only Title Changed")
#     update_resume(db=db_session, resume=resume, request=update_data)
#
#     db_session.refresh(resume)
#     assert resume.title == "Only Title Changed"
#     assert resume.layout_id == old_layout_id
#     assert resume.data == old_data
#
#
# def test_update_resume_invalid_layout_id(db_session: Session, resume: Resume):
#     update_data = ResumeUpdate(layout_id=9999)
#     with pytest.raises(HTTPException) as exc:
#         update_resume(db=db_session, resume=resume, request=update_data)
#     assert exc.value.status_code == 400
#     assert exc.value.detail == "Указанный layout_id не существует"
#
#
# def test_update_resume_no_changes_still_ok(db_session: Session, resume: Resume):
#     update_data = ResumeUpdate()
#     result = update_resume(db=db_session, resume=resume, request=update_data)
#     assert result == {"message": "Резюме успешно обновлено"}
