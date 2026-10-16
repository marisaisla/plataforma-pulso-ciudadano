import unittest

from services.opinion_metrics import eligible_surveys, survey_metrics


class OpinionMetricsTests(unittest.TestCase):
    def row(self, **changes):
        row = dict(id=1, name='Careo gubernatura', pollster='Casa',
                   fieldwork_date='2026-07-19', sample_size=1000,
                   methodology='Telefónica', source_url='https://example.org',
                   profile_result_pct=36.5, notes='Indecisos 7.7%.')
        row.update(changes)
        return row

    def test_careo_and_undecided_are_from_same_question(self):
        self.assertEqual(survey_metrics(self.row()), {'vote': 36.5, 'undecided': 7.7})

    def test_internal_approval_and_mixed_questions_are_excluded(self):
        for name in ('Interna PAN', 'Aprobación de gestión', 'Interna PAN y careo estatal'):
            self.assertEqual(survey_metrics(self.row(name=name)), {})

    def test_scores_are_not_opinion_measurements(self):
        self.assertEqual(survey_metrics(self.row(name='Puntaje de rechazo', notes='78/100')), {})
        self.assertEqual(survey_metrics(self.row(name='Dictamen de conocimiento')), {})

    def test_json_undecided_and_zero_are_preserved(self):
        row = self.row(profile_result_pct=0, notes='{"resultados":{"Aún no decide":9.7}}')
        self.assertEqual(survey_metrics(row), {'vote': 0.0, 'undecided': 9.7})

    def test_none_is_not_rejection_or_undecided(self):
        row = self.row(notes='{"resultados":{"Ninguno":32.15}}')
        self.assertEqual(survey_metrics(row), {'vote': 36.5})

    def test_missing_metadata_and_unstructured_dates_are_excluded(self):
        for change in ({'source_url': ''}, {'methodology': ''}, {'fieldwork_date': 'julio 2026'}):
            self.assertEqual(eligible_surveys([self.row(**change)]), [])

    def test_newest_first_and_invalid_percentages_excluded(self):
        rows = [self.row(), self.row(id=2, fieldwork_date='2026-09-09')]
        self.assertEqual(eligible_surveys(rows)[0][0]['id'], 2)
        self.assertEqual(survey_metrics(self.row(profile_result_pct=101, notes='')), {})


if __name__ == '__main__':
    unittest.main()
