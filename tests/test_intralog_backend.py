"""Regression checks for INTRALOG publication and intentional offer revocations."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from bootstrap import asset_definition, contract_definition, contract_policy, open_catalog_policy
from edc_offer_guard import RevocationGuardError, should_register_contract


class IntralogBackendTests(unittest.TestCase):
    def setUp(self):
        self.asset = 'intralog-missioni-agv'
        self.entry = {'asset_id': self.asset, 'label': 'Missioni AGV',
                      'description': 'Missioni di trasporto interno'}

    def test_bootstrap_publishes_manifest_metadata_and_logistics_source(self):
        payload = asset_definition(self.entry)
        self.assertEqual(payload['properties']['name'], 'Missioni AGV')
        self.assertEqual(payload['properties']['description'], self.entry['description'])
        self.assertEqual(payload['dataAddress']['baseUrl'],
                         'http://data-plane:8181/public/intralog/' + self.asset)

    def test_access_formula_preserves_all_eight_combinations_and_scope(self):
        constraint = contract_policy(self.entry)['policy']['permission'][0]['constraint'][0]
        branches = constraint['or']
        expected = ['edc:logisticsOperatorAccreditationValid',
                    'edc:intralogisticsProjectAuthorizationValid',
                    'edc:facilitySupervisionMandateValid']
        self.assertEqual([c['leftOperand'] for c in branches[0]['and']] +
                         [branches[1]['leftOperand']], expected)
        self.assertEqual(branches[0]['and'][0]['rightOperand'], 'true')
        self.assertEqual(branches[0]['and'][1]['rightOperand'], self.asset)
        self.assertEqual(branches[1]['rightOperand'], self.asset)

        def evaluate(node, claims):
            if 'or' in node:
                return any(evaluate(child, claims) for child in node['or'])
            if 'and' in node:
                return all(evaluate(child, claims) for child in node['and'])
            self.assertEqual(node['operator'], 'eq')
            return claims.get(node['leftOperand']) == node['rightOperand']

        outcomes = []
        for mask in range(8):
            claims = {name: ('true' if index == 0 else self.asset)
                      for index, name in enumerate(expected) if mask & (1 << index)}
            outcomes.append(evaluate(constraint, claims))
        self.assertEqual(outcomes, [False, False, False, True, True, True, True, True])
        self.assertFalse(evaluate(constraint, {expected[0]: 'true', expected[1]: 'intralog-other'}))
        self.assertFalse(evaluate(constraint, {expected[2]: 'intralog-other'}))

    def test_contract_references_open_catalog_and_asset_specific_policy(self):
        payload = contract_definition(self.entry)
        self.assertEqual(payload['accessPolicyId'], open_catalog_policy()['@id'])
        self.assertEqual(payload['contractPolicyId'], contract_policy(self.entry)['@id'])
        self.assertEqual(payload['assetsSelector'][0]['operandRight'], self.asset)

    def test_bootstrap_preserves_revocation_and_fails_closed_on_tampering(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertTrue(should_register_contract(root, self.asset))
            path = root / 'ui_portale/.provider-offer-archives' / (self.asset + '.json')
            path.parent.mkdir(parents=True)
            payload = {
                '@id': 'contract-scenario-a-' + self.asset,
                'edc:accessPolicyId': 'policy-catalogo-intralog',
                'edc:contractPolicyId': 'policy-scenario-a-' + self.asset,
                'edc:assetsSelector': [{'edc:operandLeft': 'id', 'edc:operator': '=',
                                        'edc:operandRight': self.asset}],
            }
            digest = hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True,
                                               separators=(',', ':')).encode()).hexdigest()
            record = {'schema': 1, 'asset_id': self.asset, 'definition_id': payload['@id'],
                      'status': 'revoked', 'payload': payload, 'sha256': digest}
            path.write_text(json.dumps(record))
            self.assertFalse(should_register_contract(root, self.asset))
            record['status'] = 'republished'
            path.write_text(json.dumps(record))
            self.assertTrue(should_register_contract(root, self.asset))
            record['status'] = 'prepared'
            path.write_text(json.dumps(record))
            with self.assertRaises(RevocationGuardError):
                should_register_contract(root, self.asset)
            record['status'] = 'revoked'
            record['payload']['edc:assetsSelector'][0]['edc:operandRight'] = 'intralog-other'
            path.write_text(json.dumps(record))
            with self.assertRaises(RevocationGuardError):
                should_register_contract(root, self.asset)


if __name__ == '__main__':
    unittest.main()
