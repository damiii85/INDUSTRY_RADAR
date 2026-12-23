from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from companies.models import Company
from .models import AccountProfile
from .test_consent import consent_payload


class AuthenticationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)
        self.csrf = self.client.get("/api/accounts/csrf/").data["csrf_token"]
        self.payload = {
            **consent_payload(),
            "login_id": "radarmember1", "password": "Sample-Secret!52",
            "password_confirm": "Sample-Secret!52",
            "email": "member@example.com",
        }

    def test_analysis_target_is_private_and_can_be_cleared(self):
        endpoint = '/api/accounts/me/analysis-target/'
        self.assertEqual(self.client.get(endpoint).status_code, 401)
        company = Company.objects.create(name='공시 표본', corp_code='00126380')
        user = get_user_model().objects.create_user(username='analysisowner')
        other = get_user_model().objects.create_user(username='analysisother')
        self.client.force_authenticate(user=user)
        self.assertIsNone(self.client.get(endpoint).data['target'])
        self.assertEqual(self.client.put(endpoint, {'company_id': 9999}, format='json').status_code, 404)
        result = self.client.put(endpoint, {'company_id': company.pk}, format='json')
        self.assertEqual(result.data['target']['id'], company.pk)
        self.client.force_authenticate(user=other)
        self.assertIsNone(self.client.get(endpoint).data['target'])
        self.client.force_authenticate(user=user)
        self.assertEqual(self.client.delete(endpoint).status_code, 204)
        self.assertIsNone(self.client.get(endpoint).data['target'])
        self.assertTrue(Company.objects.filter(pk=company.pk).exists())

    def post(self, path, data):
        return self.client.post(
            "/api/accounts/" + path + "/", data, format="json",
            HTTP_X_CSRFTOKEN=self.csrf,
        )

    def signup(self):
        return self.post("signup", self.payload)

    def login(self):
        response = self.post("login", {
            "login_id": self.payload["login_id"], "password": self.payload["password"],
        })
        if response.status_code == 200:
            self.csrf = response.data["csrf_token"]
        return response

    def test_signup_hashes_password_and_creates_profile_without_company(self):
        response = self.signup()
        self.assertEqual(response.status_code, 201)
        user = get_user_model().objects.get(username="radarmember1")
        self.assertTrue(user.check_password(self.payload["password"]))
        self.assertNotEqual(user.password, self.payload["password"])
        self.assertTrue(AccountProfile.objects.get(user=user).nickname.startswith("탐색자_"))
        self.assertEqual(response.data["user"]["login_id"], "radarmember1")
        self.assertNotIn("username", response.data["user"])
        self.assertTrue(response.data["user"]["can_change_nickname"])
        self.assertFalse(hasattr(user, "company_profile"))
        self.assertNotIn("password", response.data["user"])

    def test_invalid_signup_inputs_and_duplicate(self):
        for patch in ({"login_id": " "}, {"username": "legacy"}, {"nickname": "임의닉네임"}, {"email": "bad"}, {"password_confirm": "different"}, {"is_staff": True}, {"password": "12345678", "password_confirm": "12345678"}):
            response = self.post("signup", {**self.payload, **patch})
            self.assertEqual(response.status_code, 400, response.data)
            self.assertIn("error", response.data)
        self.assertEqual(get_user_model().objects.count(), 0)
        for login_id in ("Radar1", "radar_1", "radar!", "radar 1", "radar1 ", "레이더1"):
            with self.subTest(login_id=login_id):
                response = self.post("signup", {**self.payload, "login_id": login_id})
                self.assertEqual(response.status_code, 400)
                self.assertEqual(
                    response.data["error"]["fields"]["login_id"],
                    ["영문 소문자와 숫자만 사용해 주세요."],
                )
        self.assertEqual(self.signup().status_code, 201)
        duplicate = self.signup()
        self.assertEqual(duplicate.status_code, 400)
        self.assertEqual(
            duplicate.data["error"]["fields"]["login_id"], ["이미 존재하는 아이디입니다."],
        )

    def test_csrf_required_on_all_cookie_endpoints(self):
        for endpoint in ("signup", "login", "token/refresh", "logout"):
            response = self.client.post("/api/accounts/" + endpoint + "/", {}, format="json")
            self.assertEqual(response.status_code, 403)
            self.assertEqual(response.json()["error"]["code"], "csrf_failed")

    def test_login_refresh_rotation_logout_and_me(self):
        self.signup()
        response = self.login()
        self.assertEqual(response.status_code, 200)
        cookie_name = settings.JWT_REFRESH_COOKIE_NAME
        self.assertTrue(response.cookies[cookie_name]["httponly"])
        self.assertEqual(response.cookies[cookie_name]["path"], "/api/accounts/")
        self.assertNotIn("refresh", response.data)
        old_refresh = self.client.cookies[cookie_name].value
        access = response.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + access)
        self.assertEqual(self.client.get("/api/accounts/me/").status_code, 200)
        self.client.credentials()
        self.assertEqual(self.post("token/refresh", {}).status_code, 200)
        new_refresh = self.client.cookies[cookie_name].value
        self.assertNotEqual(old_refresh, new_refresh)
        self.client.cookies[cookie_name] = old_refresh
        self.assertEqual(self.post("token/refresh", {}).status_code, 401)
        self.client.cookies[cookie_name] = new_refresh
        self.assertEqual(self.post("logout", {}).status_code, 204)
        self.assertEqual(self.post("logout", {}).status_code, 204)
        self.client.cookies[cookie_name] = new_refresh
        self.assertEqual(self.post("token/refresh", {}).status_code, 401)

    def test_bad_credentials_and_disabled_user(self):
        self.assertEqual(self.login().status_code, 401)
        self.signup()
        self.login()
        get_user_model().objects.update(is_active=False)
        self.assertEqual(self.post("token/refresh", {}).status_code, 401)
        self.assertEqual(self.login().status_code, 401)

    def test_anonymous_invalid_expired_token_and_wrong_method(self):
        self.assertEqual(self.client.get("/api/accounts/me/").status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer invalid")
        self.assertEqual(self.client.get("/api/accounts/me/").status_code, 401)
        self.signup()
        user = get_user_model().objects.get()
        expired = AccessToken.for_user(user)
        expired.set_exp(lifetime=timedelta(seconds=-1))
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + str(expired))
        self.assertEqual(self.client.get("/api/accounts/me/").status_code, 401)
        self.assertEqual(self.client.get("/api/accounts/login/").status_code, 405)

    def test_auth_rate_limit(self):
        statuses = [self.login().status_code for _ in range(21)]
        self.assertEqual(statuses[-1], 429)

    def authorize(self):
        self.signup()
        response = self.login()
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + response.data["access"])

    def test_nickname_update_and_immutable_login_id(self):
        self.authorize()
        response = self.client.patch("/api/accounts/me/", {"nickname": "새닉네임"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["user"]["nickname"], "새닉네임")
        self.assertTrue(response.data["user"]["can_change_nickname"])
        locked = self.client.patch("/api/accounts/me/", {"nickname": "다시변경"}, format="json")
        self.assertEqual(locked.status_code, 200)
        self.assertEqual(locked.data["user"]["nickname"], "다시변경")
        self.assertTrue(locked.data["user"]["can_change_nickname"])
        for payload in ({"nickname": " "}, {"login_id": "other"}, {"user_id": 2, "nickname": "새이름"}):
            self.assertEqual(self.client.patch("/api/accounts/me/", payload, format="json").status_code, 400)

    def test_company_create_replace_and_validation(self):
        self.authorize()
        url = "/api/accounts/me/company/"
        self.assertIsNone(self.client.get(url).data["company_profile"])
        payload = {"company_name": "예시기업", "industry": "software", "business_description": "공개 가능한 제품 기술과 주요 고객군에 대한 소개입니다."}
        self.assertEqual(self.client.put(url, payload, format="json").status_code, 201)
        self.assertEqual(self.client.put(url, {**payload, "interests": "로봇"}, format="json").status_code, 200)
        for patch in ({"industry": "bad"}, {"business_description": "짧음"}, {"user_id": 2}):
            self.assertEqual(self.client.put(url, {**payload, **patch}, format="json").status_code, 400)
        self.assertEqual(self.client.get(url).data["company_profile"]["interests"], "로봇")

    def test_company_and_nickname_are_private(self):
        from .models import MemberCompanyProfile
        self.authorize()
        first = get_user_model().objects.get(username="radarmember1")
        other = get_user_model().objects.create_user(username="other_member", password="Other-Secret!52")
        AccountProfile.objects.create(user=other, nickname="다른회원")
        MemberCompanyProfile.objects.create(user=other, company_name="비공개기업", industry="other", business_description="다른 회원의 비공개 회사 소개와 제품 정보입니다.")
        self.assertIsNone(self.client.get("/api/accounts/me/company/").data["company_profile"])
        self.client.patch("/api/accounts/me/", {"nickname": "수정닉네임"}, format="json")
        other.account_profile.refresh_from_db()
        self.assertEqual(other.account_profile.nickname, "다른회원")
        self.assertEqual(first.pk, self.client.get("/api/accounts/me/").data["user"]["id"])
        self.client.credentials()
        self.assertEqual(self.client.get("/api/accounts/me/company/").status_code, 401)
