from django.test import SimpleTestCase


class NotFoundTests(SimpleTestCase):
    def test_missing_pages_offer_solver_and_grapher(self):
        for path in ("/no-such-page/", "/solve/nothing/here", "/graph/missing"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 404)
                self.assertTemplateUsed(response, "404.html")
                self.assertTemplateUsed(response, "base.html")

                # Exclude the links in the shared navigation and footer.
                html = response.content.decode(response.charset)
                main = html.split("<main", 1)[1].split("</main>", 1)[0]
                self.assertIn("404 – Page not found", main)
                self.assertIn('href="/solve/"', main)
                self.assertIn('href="/graph/"', main)
