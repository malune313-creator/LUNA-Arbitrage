import unittest

from core_market_data.source_paths import DataAccessPath, SourceMetadata


class SourceMetadataTests(unittest.TestCase):
    def test_public_path_has_independent_identity_without_credentials(self):
        source = SourceMetadata(
            venue="ramzinex",
            access_path=DataAccessPath.PUBLIC,
            transport="rest",
            endpoint_id="market-pairs",
        )
        self.assertTrue(source.trust_eligible_by_access_policy)
        self.assertEqual(source.source_id, "ramzinex:public:rest:market-pairs")

    def test_authenticated_path_is_provisional_until_scope_is_verified(self):
        source = SourceMetadata(
            venue="ramzinex",
            access_path=DataAccessPath.AUTHENTICATED,
            transport="rest",
            endpoint_id="account-market-data",
            credential_profile="ramzinex-readonly",
        )
        self.assertFalse(source.trust_eligible_by_access_policy)

    def test_authenticated_path_becomes_access_eligible_after_scope_verification(self):
        source = SourceMetadata(
            venue="ramzinex",
            access_path=DataAccessPath.AUTHENTICATED,
            transport="rest",
            endpoint_id="verified-readonly-market-data",
            credential_profile="ramzinex-readonly",
            auth_scope_verified=True,
        )
        self.assertTrue(source.trust_eligible_by_access_policy)

    def test_public_path_rejects_credential_profile(self):
        with self.assertRaises(ValueError):
            SourceMetadata(
                venue="ramzinex",
                access_path=DataAccessPath.PUBLIC,
                transport="rest",
                endpoint_id="market-pairs",
                credential_profile="must-not-be-here",
            )

    def test_authenticated_path_requires_profile_name(self):
        with self.assertRaises(ValueError):
            SourceMetadata(
                venue="ramzinex",
                access_path=DataAccessPath.AUTHENTICATED,
                transport="rest",
                endpoint_id="private-endpoint",
            )

    def test_source_identity_never_contains_profile_or_secret(self):
        source = SourceMetadata(
            venue="ramzinex",
            access_path=DataAccessPath.AUTHENTICATED,
            transport="rest",
            endpoint_id="verified-readonly-market-data",
            credential_profile="customer-prod-key",
        )
        self.assertNotIn("customer-prod-key", source.source_id)


if __name__ == "__main__":
    unittest.main()
