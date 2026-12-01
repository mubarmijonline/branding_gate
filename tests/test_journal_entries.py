"""
Manual journal entries (George, 2026-12-01): Finance writes an entry by hand on
any accounts of the tree, debit and credit, two lines or more, and it is on the
Finance Tree, the trial balance, the ledgers and the statements at once.
"""

import testdb  # noqa: F401  first: the test database, not the live one
import datetime
import unittest

import branding_gate


def login(web, uid):
    perms, role = branding_gate.load_permissions(uid)
    with web.session_transaction() as s:
        s.update({'user_id': uid, 'mobile': 'm', 'email': 'e', 'username': 'u', 'name': 'Tester',
                  'roles': [role], 'perms': perms, 'role_code': role})


class JournalEntryTest(unittest.TestCase):

    def setUp(self):
        branding_gate.app.config['TESTING'] = True
        self.conn, self.cur = branding_gate.connection()
        self.addCleanup(self.conn.close)
        self.cur.execute("SELECT u.id FROM user u JOIN rbac_role r ON r.id = u.rbac_role_id "
                         "WHERE r.code = 'finance_manager' AND u.is_active = 1 LIMIT 1")
        self.web = branding_gate.app.test_client()
        login(self.web, self.cur.fetchone()['id'])
        self.today = datetime.date.today().isoformat()

    def account(self, code):
        self.cur.execute("SELECT id FROM finance_categories WHERE account_code = %s", (code,))
        return str(self.cur.fetchone()['id'])

    def post(self, lines, **more):
        return self.web.post('/api/finance/journal-entries', json=dict({'date': self.today, 'lines': lines}, **more))

    def count(self):
        self.conn.commit()   # a fresh snapshot
        self.cur.execute("SELECT COUNT(*) AS n FROM journal_entry")
        return self.cur.fetchone()['n']

    def node(self, code):
        tree = self.web.get('/api/finance/tree').get_json()
        self.assertTrue(tree['balanced'], (tree['debit'], tree['credit']))
        return branding_gate.chart_find(tree['classes'], code)

    def test_the_accounts_are_every_postable_row_of_the_tree(self):
        accounts = self.web.get('/api/finance/journal-entries/accounts').get_json()['accounts']
        keys = {a['key'] for a in accounts}
        self.assertIn(self.account('6201'), keys)
        self.assertNotIn(self.account('62'), keys)       # a group
        self.assertNotIn(self.account('1101'), keys)     # its payment methods stand for it
        for prefix in ('pm-', 'cli-', 'sup-'):
            self.assertTrue(any(k.startswith(prefix) for k in keys), prefix)

    def test_an_entry_of_three_lines_reaches_the_tree_the_trial_balance_and_the_journal(self):
        before = {c: self.node(c) for c in ('6201', '2109', '2105')}
        r = self.post([{'account': self.account('6201'), 'debit': 1000, 'memo': 'November salaries'},
                       {'account': self.account('2109'), 'credit': 900},
                       {'account': self.account('2105'), 'credit': 100}], description='Salaries accrued')
        body = r.get_json()
        self.assertEqual(r.status_code, 200, body)
        code = body['entry'][0]['transaction_code']
        self.assertRegex(code, r'^JE-\d{6}$')
        self.assertEqual([(l['debit'], l['credit']) for l in body['entry']], [(1000.0, 0.0), (0.0, 900.0), (0.0, 100.0)])
        self.assertAlmostEqual(self.node('6201')['debit'] - before['6201']['debit'], 1000)
        self.assertAlmostEqual(self.node('2109')['credit'] - before['2109']['credit'], 900)
        self.assertAlmostEqual(self.node('2105')['credit'] - before['2105']['credit'], 100)
        tb = self.web.get('/api/finance/trial-balance?start_date=%s&end_date=%s' % (self.today, self.today)).get_json()
        self.assertTrue(tb['balanced'], tb['totals'])
        ledger = self.web.get('/api/finance/tree/ledger?code=6201').get_json()
        mine = [x for x in ledger['rows'] if x['ref'] == code]
        self.assertEqual([(x['source'], x['debit']) for x in mine], [('journal', 1000.0)])
        journal = self.web.get('/api/finance/transactions?status=approved').get_json()['transactions']
        self.assertEqual(len([t for t in journal if t.get('kind') == 'journal' and t['transaction_code'] == code]), 3)
        only = self.web.get('/api/finance/transactions?status=approved&type=journal').get_json()['transactions']
        self.assertTrue(only and all(t['kind'] == 'journal' for t in only))
        one = self.web.get('/api/finance/journal-entries/%d' % body['id']).get_json()
        self.assertTrue(one['can_reverse'])
        self.assertEqual(one['lines'][0]['memo'], 'November salaries')

    def test_what_does_not_balance_or_is_not_an_entry_is_refused_and_nothing_is_written(self):
        a, b, before = self.account('6201'), self.account('2109'), self.count()
        cases = [
            ([{'account': a, 'debit': 100}, {'account': b, 'credit': 90}], 'does not balance'),
            ([{'account': a, 'debit': 100}], 'at least two lines'),
            ([{'account': a, 'debit': 100, 'credit': 100}, {'account': b, 'credit': 100}], 'not both'),
            ([{'account': a, 'debit': 100}, {'account': '', 'credit': 100}], 'Choose an account'),
            ([{'account': a, 'debit': 100}, {'account': b}], 'enter the amount'),
            ([{'account': a, 'debit': -5}, {'account': b, 'credit': -5}], 'negative'),
            ([{'account': a, 'debit': 'x'}, {'account': b, 'credit': 1}], 'not a number'),
            ([{'account': self.account('62'), 'debit': 100}, {'account': b, 'credit': 100}], 'Choose an account under'),
            ([{'account': self.account('1101'), 'debit': 100}, {'account': b, 'credit': 100}], 'payment method'),
            ([{'account': 'pm-999999', 'debit': 100}, {'account': b, 'credit': 100}], 'payment method'),
        ]
        for lines, why in cases:
            r = self.post(lines)
            self.assertEqual(r.status_code, 400, (why, r.get_json()))
            self.assertIn(why, r.get_json()['error'])
        self.assertEqual(self.post([{'account': a, 'debit': 1}, {'account': b, 'credit': 1}], date='').status_code, 400)
        self.assertEqual(self.count(), before)

    def test_a_line_on_a_payment_method_moves_its_balance_and_a_reversal_moves_it_back(self):
        self.cur.execute("SELECT id, current_balance FROM payment_methods WHERE is_active = TRUE AND method_type = 'bank' LIMIT 1")
        pm = self.cur.fetchone()
        key, had = 'pm-%d' % pm['id'], float(pm['current_balance'])

        def balance():
            self.conn.commit()
            self.cur.execute("SELECT current_balance FROM payment_methods WHERE id = %s", (pm['id'],))
            return float(self.cur.fetchone()['current_balance'])

        body = self.post([{'account': key, 'debit': 500}, {'account': self.account('3101'), 'credit': 500}],
                         description='Capital paid in').get_json()
        self.assertTrue(body['success'], body)
        self.assertAlmostEqual(balance(), had + 500)
        self.cur.execute("SELECT change_type, change_amount FROM payment_method_balance_history "
                         "WHERE payment_method_id = %s ORDER BY id DESC LIMIT 1", (pm['id'],))
        last = self.cur.fetchone()
        self.assertEqual((last['change_type'], float(last['change_amount'])), ('adjustment', 500.0))
        self.assertTrue(self.node('1102'))   # the tree still balances

        back = self.web.post('/api/finance/journal-entries/%d/reverse' % body['id']).get_json()
        self.assertTrue(back['success'], back)
        self.assertAlmostEqual(balance(), had)
        self.assertEqual(back['entry'][0]['reverses'], body['entry'][0]['transaction_code'])
        self.assertEqual((back['entry'][0]['debit'], back['entry'][0]['credit']), (0.0, 500.0))
        # Once, and a reversal is not itself reversed.
        self.assertEqual(self.web.post('/api/finance/journal-entries/%d/reverse' % body['id']).status_code, 400)
        self.assertEqual(self.web.post('/api/finance/journal-entries/%d/reverse' % back['id']).status_code, 400)
        self.assertFalse(self.web.get('/api/finance/journal-entries/%d' % body['id']).get_json()['can_reverse'])

        # More than is in it cannot go out, and the refused entry leaves nothing behind.
        before = self.count()
        r = self.post([{'account': self.account('6201'), 'debit': had + 1}, {'account': key, 'credit': had + 1}])
        self.assertEqual(r.status_code, 400, r.get_json())
        self.assertIn('not enough', r.get_json()['error'])
        self.assertEqual(self.count(), before)
        self.assertAlmostEqual(balance(), had)

    def test_a_line_on_a_client_or_a_supplier_is_on_their_statement(self):
        self.cur.execute("SELECT id FROM client WHERE account_code IS NOT NULL LIMIT 1")
        client = self.cur.fetchone()['id']
        self.cur.execute("SELECT id FROM supplier WHERE account_code IS NOT NULL LIMIT 1")
        supplier = self.cur.fetchone()['id']
        owed = branding_gate.account_statement(self.cur, client_id=client)['closing']
        owe = branding_gate.supplier_statement(self.cur, supplier)['closing']
        tree_before = self.node(branding_gate.SUPPLIER_ACCOUNT)['credit']
        body = self.post([{'account': 'cli-%d' % client, 'debit': 300, 'memo': 'Late fee'},
                          {'account': self.account('5101'), 'debit': 200},
                          {'account': 'sup-%d' % supplier, 'credit': 200},
                          {'account': self.account('4201'), 'credit': 300}]).get_json()
        self.assertTrue(body['success'], body)
        self.conn.commit()
        statement = branding_gate.account_statement(self.cur, client_id=client)
        self.assertAlmostEqual(statement['closing'] - owed, 300)
        self.assertIn('Journal entry ' + body['entry'][0]['transaction_code'], [e['label'] for e in statement['entries']])
        self.assertAlmostEqual(branding_gate.supplier_statement(self.cur, supplier)['closing'] - owe, 200)
        # Counted once on the tree, on the supplier's own account.
        self.assertAlmostEqual(self.node(branding_gate.SUPPLIER_ACCOUNT)['credit'] - tree_before, 200)

    def test_only_who_approves_finance_transactions_posts_an_entry(self):
        self.cur.execute("""SELECT u.id FROM user u JOIN rbac_role r ON r.id = u.rbac_role_id
                            WHERE u.is_active = 1 AND r.code NOT IN ('admin', 'finance_manager') ORDER BY u.id""")
        for row in self.cur.fetchall():
            perms, _ = branding_gate.load_permissions(row['id'])
            if branding_gate.rbac.resolve(perms, 'finance_txn.approve') is None:
                web = branding_gate.app.test_client()
                login(web, row['id'])
                lines = [{'account': self.account('6201'), 'debit': 1}, {'account': self.account('2109'), 'credit': 1}]
                self.assertEqual(web.post('/api/finance/journal-entries', json={'date': self.today, 'lines': lines},
                                          headers={'Accept': 'application/json'}).status_code, 403)
                self.assertEqual(web.get('/api/finance/journal-entries/accounts',
                                         headers={'Accept': 'application/json'}).status_code, 403)
                return
        self.skipTest('everyone active approves finance transactions')


if __name__ == '__main__':
    unittest.main()
