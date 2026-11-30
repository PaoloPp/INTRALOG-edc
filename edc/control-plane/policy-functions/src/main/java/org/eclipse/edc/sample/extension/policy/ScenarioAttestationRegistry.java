/*
 *  Copyright (c) 2026 Contributors to the Scenario A thesis prototype
 *
 *  This program and the accompanying materials are made available under the
 *  terms of the Apache License, Version 2.0 which is available at
 *  https://www.apache.org/licenses/LICENSE-2.0
 *
 *  SPDX-License-Identifier: Apache-2.0
 *
 *  Contributors:
 *       Scenario A thesis prototype - initial implementation
 *
 */

package org.eclipse.edc.sample.extension.policy;

import org.eclipse.edc.spi.types.TypeManager;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Predicate;

/**
 * Registro locale di attestazioni simulate per lo Scenario A INTRALOG.
 *
 * Non verifica firme digitali o Verifiable Credentials e non autentica i
 * partecipanti: il controllo dell'identita' resta affidato all'IAM mock.
 * Se mancano informazioni essenziali, la singola verifica restituisce false.
 */
public final class ScenarioAttestationRegistry {

    private static final String LOGISTICS_ACCREDITATION = "ExperimentalLogisticsOperatorAccreditation";
    private static final String INTRALOGISTICS_PROJECT = "ExperimentalIntralogisticsProjectAuthorization";
    private static final String FACILITY_MANDATE = "ExperimentalFacilitySupervisionMandate";

    private final Map<?, ?> root;
    private final String trustedIssuer;

    public ScenarioAttestationRegistry(Path jsonPath, TypeManager typeManager) {
        Objects.requireNonNull(jsonPath, "jsonPath");
        Objects.requireNonNull(typeManager, "typeManager");
        try {
            var content = Files.readString(jsonPath, StandardCharsets.UTF_8);
            var parsed = typeManager.readValue(content, Map.class);
            if (parsed == null) {
                throw new IllegalArgumentException("Il registro JSON e' vuoto");
            }
            root = parsed;
            trustedIssuer = nonBlankString(root.get("trusted_issuer"));
            if (trustedIssuer == null || !(root.get("registry") instanceof Map<?, ?>)) {
                throw new IllegalArgumentException("Mancano trusted_issuer o registry");
            }
        } catch (IOException | RuntimeException e) {
            // Il Provider non deve avviarsi con un registro non leggibile.
            throw new IllegalStateException("Impossibile caricare il registro Scenario A: " + jsonPath, e);
        }
    }

    /** R1: operatore logistico italiano con accreditamento attivo e valido. */
    public boolean isAccreditedLogisticsOperator(String consumerId, LocalDate onDate) {
        return hasValidCredential(consumerId, LOGISTICS_ACCREDITATION, onDate, claims ->
                "logistics_operator".equals(claims.get("organization_type")) &&
                        "IT".equals(claims.get("country_code")) &&
                        "active".equals(claims.get("accreditation_status")));
    }

    /** R2: progetto di intralogistica approvato del medesimo Consumer e valido per l'asset. */
    public boolean hasApprovedIntralogisticsProject(String consumerId, String assetId, LocalDate onDate) {
        if (nonBlankString(assetId) == null) {
            return false;
        }
        return hasValidCredential(consumerId, INTRALOGISTICS_PROJECT, onDate, claims ->
                nonBlankString(claims.get("project_id")) != null &&
                        isApprovedProjectType(claims.get("project_type")) &&
                        "approved".equals(claims.get("project_status")) &&
                        scopeContains(claims.get("asset_scope"), assetId));
    }

    /** R3: gestore di stabilimento con mandato di supervisione attivo e valido per l'asset. */
    public boolean hasActiveFacilityMandate(String consumerId, String assetId, LocalDate onDate) {
        if (nonBlankString(assetId) == null) {
            return false;
        }
        return hasValidCredential(consumerId, FACILITY_MANDATE, onDate, claims ->
                "facility_operator".equals(claims.get("organization_type")) &&
                        "intralogistics_supervision".equals(claims.get("mandate_type")) &&
                        "active".equals(claims.get("mandate_status")) &&
                        scopeContains(claims.get("asset_scope"), assetId));
    }

    private boolean hasValidCredential(String consumerId, String expectedType, LocalDate onDate,
                                       Predicate<Map<?, ?>> checkClaims) {
        if (nonBlankString(consumerId) == null || onDate == null) {
            return false;
        }
        var registry = (Map<?, ?>) root.get("registry");
        if (!(registry.get(consumerId) instanceof List<?> credentials)) {
            return false;
        }
        for (var entry : credentials) {
            if (entry instanceof Map<?, ?> credential &&
                    validCommonFields(credential, consumerId, expectedType, onDate) &&
                    credential.get("claims") instanceof Map<?, ?> claims &&
                    checkClaims.test(claims)) {
                return true;
            }
        }
        return false;
    }

    private boolean validCommonFields(Map<?, ?> credential, String consumerId,
                                      String expectedType, LocalDate onDate) {
        if (!trustedIssuer.equals(credential.get("issuer_id")) ||
                !consumerId.equals(credential.get("subject_id")) ||
                !expectedType.equals(credential.get("credential_type")) ||
                nonBlankString(credential.get("credential_id")) == null ||
                !"active".equals(credential.get("status")) ||
                !Boolean.FALSE.equals(credential.get("revoked"))) {
            return false;
        }
        try {
            var validFrom = LocalDate.parse(Objects.requireNonNull(
                    nonBlankString(credential.get("valid_from"))));
            var validUntil = LocalDate.parse(Objects.requireNonNull(
                    nonBlankString(credential.get("valid_until"))));
            return !validFrom.isAfter(validUntil) &&
                    !onDate.isBefore(validFrom) &&
                    !onDate.isAfter(validUntil);
        } catch (DateTimeParseException | NullPointerException e) {
            return false;
        }
    }

    private static boolean isApprovedProjectType(Object value) {
        return "material_flow_coordination".equals(value) ||
                "intralogistics_optimization".equals(value) ||
                "predictive_maintenance".equals(value);
    }

    private static boolean scopeContains(Object scope, String assetId) {
        return scope instanceof List<?> assets && assets.contains(assetId);
    }

    private static String nonBlankString(Object value) {
        return value instanceof String s && !s.isBlank() ? s : null;
    }
}
