package com.findoc.service.agent;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class QueryFacetExtractorTest {
    @Test
    void expandsCompoundQuestionsIntoLexicalAlternatives() {
        String query = "What notice and fee apply, and is same-day termination allowed?";

        String expanded = QueryFacetExtractor.expandForLexicalSearch(query);

        assertThat(expanded)
            .contains("What notice")
            .contains("fee apply")
            .contains("same-day termination allowed")
            .contains(" OR ");
    }

    @Test
    void leavesSingleFacetQuestionsUnchanged() {
        String query = "What is the annual retainer?";

        assertThat(QueryFacetExtractor.expandForLexicalSearch(query)).isEqualTo(query);
    }
}
