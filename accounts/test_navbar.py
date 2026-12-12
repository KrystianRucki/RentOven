from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class NavbarTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(email='anna@example.com', first_name='Anna', password='Str0ng-Passw0rd!')

    def test_navbar_is_its_own_template(self):
        response = self.client.get(reverse('home'))

        self.assertTemplateUsed(response, 'includes/navbar.html')

    def test_logo_links_to_home_page(self):
        for url in (reverse('home'), reverse('accounts:login'), reverse('accounts:register')):
            with self.subTest(url=url):
                self.assertContains(self.client.get(url), f'<a class="brand" href="{reverse("home")}">')

    def test_anonymous_visitor_sees_sign_in_and_create_account(self):
        response = self.client.get(reverse('home'))

        self.assertContains(response, f'href="{reverse("accounts:login")}"')
        self.assertContains(response, f'href="{reverse("accounts:register")}"')
        self.assertNotContains(response, 'class="site-nav__logout"')
        self.assertNotContains(response, f'href="{reverse("panel")}"')

    def test_signed_in_user_sees_name_panel_link_and_sign_out(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('home'))

        self.assertContains(response, '<span class="site-nav__name">Anna</span>', html=False)
        self.assertContains(response, f'class="site-nav__link" href="{reverse("panel")}"')
        self.assertContains(response, f'class="site-nav__logout" method="post" action="{reverse("accounts:logout")}"')
        self.assertNotContains(response, f'href="{reverse("accounts:register")}"')

    def test_user_name_comes_first_in_signed_in_navbar(self):
        self.client.force_login(self.user)

        html = self.client.get(reverse('home')).content.decode()

        name = html.index('class="site-nav__user"')
        self.assertLess(name, html.index(f'href="{reverse("panel")}"'))
        self.assertLess(name, html.index('class="site-nav__logout"'))

    def test_signed_in_user_sees_create_order_link(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('home'))

        self.assertContains(response, f'class="site-nav__link" href="{reverse("orders:create")}">Create order</a>')

    def test_create_order_link_is_marked_on_the_order_form(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('orders:create'))

        self.assertContains(response, f'href="{reverse("orders:create")}" aria-current="page"')

    def test_anonymous_visitor_has_no_create_order_link(self):
        self.assertNotContains(self.client.get(reverse('home')), reverse('orders:create'))

    def test_current_page_is_marked_in_navbar(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('panel'))

        self.assertContains(response, f'href="{reverse("panel")}" aria-current="page"')

    def test_sign_out_from_navbar_logs_out(self):
        self.client.force_login(self.user)

        response = self.client.post(reverse('accounts:logout'))

        self.assertRedirects(response, reverse('accounts:login'))
        self.assertContains(self.client.get(reverse('home')), f'href="{reverse("accounts:login")}"')

    def test_user_name_is_escaped(self):
        self.user.first_name = '<script>x</script>'
        self.user.save()
        self.client.force_login(self.user)

        response = self.client.get(reverse('home'))

        self.assertNotContains(response, '<script>x</script>')
        self.assertContains(response, '&lt;script&gt;x&lt;/script&gt;')
