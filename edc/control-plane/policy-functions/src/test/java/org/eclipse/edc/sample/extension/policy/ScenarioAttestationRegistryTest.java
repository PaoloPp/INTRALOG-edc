/*
 * Copyright (c) 2026 INTRALOG contributors
 * SPDX-License-Identifier: Apache-2.0
 */
package org.eclipse.edc.sample.extension.policy;

import org.eclipse.edc.spi.types.TypeManager;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.lang.reflect.Proxy;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

class ScenarioAttestationRegistryTest {
    private static final String ASSET = "intralog-missioni-agv";
    private static final String SUBJECT = "logistics_operator_01";
    private static final LocalDate DATE = LocalDate.of(2026, 11, 30);

    @TempDir
    Path directory;

    private Map<String, Object> credential(int requirement) {
        var value = new HashMap<String, Object>();
        value.put("issuer_id", "test_credential_authority");
        value.put("subject_id", SUBJECT);
        value.put("credential_id", "test-" + requirement);
        value.put("valid_from", "2026-01-01");
        value.put("valid_until", "2027-12-31");
        value.put("status", "active");
        value.put("revoked", false);
        Map<String, Object> claims;
        if (requirement == 0) {
            value.put("credential_type", "ExperimentalLogisticsOperatorAccreditation");
            claims = Map.of("organization_type", "logistics_operator", "country_code", "IT",
                    "accreditation_status", "active");
        } else if (requirement == 1) {
            value.put("credential_type", "ExperimentalIntralogisticsProjectAuthorization");
            claims = Map.of("project_id", "intralog-demo", "project_type", "intralogistics_optimization",
                    "project_status", "approved", "asset_scope", List.of(ASSET));
        } else {
            value.put("credential_type", "ExperimentalFacilitySupervisionMandate");
            claims = Map.of("organization_type", "facility_operator", "mandate_type", "intralogistics_supervision",
                    "mandate_status", "active", "asset_scope", List.of(ASSET));
        }
        value.put("claims", new HashMap<>(claims));
        return value;
    }

    private ScenarioAttestationRegistry registry(List<Map<String, Object>> credentials) throws Exception {
        var document = Map.of("trusted_issuer", "test_credential_authority",
                "registry", Map.of(SUBJECT, credentials));
        var file = directory.resolve("attestazioni.json");
        Files.writeString(file, "{}");
        // Supply decoded JSON at the TypeManager boundary; exercise the real registry checks.
        var types = (TypeManager) Proxy.newProxyInstance(TypeManager.class.getClassLoader(),
                new Class<?>[]{TypeManager.class}, (proxy, method, args) -> document);
        return new ScenarioAttestationRegistry(file, types);
    }

    @Test
    void retainsEightAuthorizationCombinations() throws Exception {
        for (int mask = 0; mask < 8; mask++) {
            var credentials = new ArrayList<Map<String, Object>>();
            for (int requirement = 0; requirement < 3; requirement++) {
                if ((mask & (1 << requirement)) != 0) {
                    credentials.add(credential(requirement));
                }
            }
            var registry = registry(credentials);
            var first = registry.isAccreditedLogisticsOperator(SUBJECT, DATE);
            var second = registry.hasApprovedIntralogisticsProject(SUBJECT, ASSET, DATE);
            var third = registry.hasActiveFacilityMandate(SUBJECT, ASSET, DATE);
            assertEquals((mask & 1) != 0, first);
            assertEquals((mask & 2) != 0, second);
            assertEquals((mask & 4) != 0, third);
            assertEquals(mask == 3 || mask >= 4, (first && second) || third);
        }
    }

    @Test
    void rejectsUnknownSubjectAndOutOfScopeAssets() throws Exception {
        var registry = registry(List.of(credential(0), credential(1), credential(2)));
        assertFalse(registry.isAccreditedLogisticsOperator("unknown", DATE));
        assertFalse(registry.hasApprovedIntralogisticsProject(SUBJECT, "intralog-other", DATE));
        assertFalse(registry.hasActiveFacilityMandate(SUBJECT, "intralog-other", DATE));
        assertFalse(registry.hasApprovedIntralogisticsProject(SUBJECT, "", DATE));
        assertFalse(registry.hasActiveFacilityMandate(SUBJECT, null, DATE));
    }

    @Test
    void rejectsRevokedExpiredUntrustedAndMismatchedCredentials() throws Exception {
        for (var field : List.of("revoked", "valid_until", "issuer_id", "subject_id")) {
            var credential = credential(0);
            credential.put(field, switch (field) {
                case "revoked" -> true;
                case "valid_until" -> "2025-12-31";
                default -> "untrusted";
            });
            assertFalse(registry(List.of(credential)).isAccreditedLogisticsOperator(SUBJECT, DATE));
        }
    }

    @Test
    void rejectsOldMuseumCredentialAndIncorrectProjectType() throws Exception {
        var old = credential(0);
        old.put("credential_type", "ExperimentalMuseumAccreditation");
        assertFalse(registry(List.of(old)).isAccreditedLogisticsOperator(SUBJECT, DATE));
        var project = credential(1);
        project.put("claims", Map.of("project_id", "intralog-demo", "project_type", "unapproved",
                "project_status", "approved", "asset_scope", List.of(ASSET)));
        assertFalse(registry(List.of(project)).hasApprovedIntralogisticsProject(SUBJECT, ASSET, DATE));
    }
}
