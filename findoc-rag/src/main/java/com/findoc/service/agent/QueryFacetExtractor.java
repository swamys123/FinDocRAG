package com.findoc.service.agent;

import java.util.LinkedHashSet;
import java.util.regex.Pattern;

final class QueryFacetExtractor {
    private static final Pattern FACET_SEPARATOR = Pattern.compile(
        "(?i)\\b(?:and|or|versus|vs\\.?|compared\\s+with|as\\s+well\\s+as)\\b|[;,?]");
    private static final Pattern WORD = Pattern.compile("[\\p{L}\\p{N}]+");

    private QueryFacetExtractor() {}

    static String expandForLexicalSearch(String query) {
        String[] parts = FACET_SEPARATOR.split(query);
        LinkedHashSet<String> facets = new LinkedHashSet<>();
        for (String part : parts) {
            String facet = part.trim();
            if (WORD.matcher(facet).results().count() >= 2) {
                facets.add(facet);
            }
        }
        if (facets.size() <= 1) {
            return query;
        }
        facets.add(query.trim());
        return String.join(" OR ", facets);
    }
}
