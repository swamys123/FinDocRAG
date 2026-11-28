package com.findoc.integration;

import com.findoc.entity.Document;
import com.findoc.entity.DocumentChunk;
import com.findoc.entity.Tenant;
import com.findoc.entity.User;
import com.findoc.repository.DocumentChunkRepository;
import com.findoc.repository.DocumentRepository;
import com.findoc.repository.TenantRepository;
import com.findoc.repository.UserRepository;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.KafkaContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import org.springframework.transaction.annotation.Transactional;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@Testcontainers
@Tag("integration")
class PostgresKafkaIntegrationTest {
    @Container
    static PostgreSQLContainer<?> postgres = new PostgreSQLContainer<>("pgvector/pgvector:pg16")
        .withDatabaseName("findoc")
        .withUsername("findoc")
        .withPassword("findoc");

    @Container
    static KafkaContainer kafka = new KafkaContainer(DockerImageName.parse("confluentinc/cp-kafka:7.6.1"));

    @Autowired
    private TenantRepository tenantRepository;

    @Autowired
    private UserRepository userRepository;

    @Autowired
    private DocumentRepository documentRepository;

    @Autowired
    private DocumentChunkRepository chunkRepository;

    @DynamicPropertySource
    static void registerProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("spring.datasource.driver-class-name", postgres::getDriverClassName);
        registry.add("spring.kafka.bootstrap-servers", kafka::getBootstrapServers);
        registry.add("spring.liquibase.enabled", () -> "true");
        registry.add("spring.liquibase.change-log",
            () -> "classpath:/db/changelog/db.changelog-master.xml");
        registry.add("spring.jpa.properties.hibernate.dialect",
            () -> "org.hibernate.dialect.PostgreSQLDialect");
        registry.add("spring.jpa.hibernate.ddl-auto", () -> "validate");
    }

    @Test
    void contextLoadsWithRealPostgresAndKafka() {
        assertThat(postgres.isRunning()).isTrue();
        assertThat(kafka.isRunning()).isTrue();
    }

    @Test
    @Transactional
    void hybridRetrievalCombinesLexicalEvidenceWithoutCrossingTenantOrDocumentScope() {
        Tenant firstTenant = tenantRepository.saveAndFlush(new Tenant("first-" + UUID.randomUUID()));
        Tenant secondTenant = tenantRepository.saveAndFlush(new Tenant("second-" + UUID.randomUUID()));
        User firstUser = userRepository.saveAndFlush(new User(
            firstTenant, "first-" + UUID.randomUUID(), "first@example.test", "test-password-hash"));
        User secondUser = userRepository.saveAndFlush(new User(
            secondTenant, "second-" + UUID.randomUUID(), "second@example.test", "test-password-hash"));
        Document firstDocument = documentRepository.saveAndFlush(
            new Document(firstTenant, firstUser, "first.txt", "text/plain"));
        Document secondDocument = documentRepository.saveAndFlush(
            new Document(secondTenant, secondUser, "second.txt", "text/plain"));

        float[] queryEmbedding = embeddingWithValue(1.0f);
        DocumentChunk vectorMatch = new DocumentChunk(firstDocument, firstTenant, 0, "Generic policy material.");
        vectorMatch.setEmbedding(queryEmbedding);
        chunkRepository.saveAndFlush(vectorMatch);

        DocumentChunk lexicalMatch = new DocumentChunk(
            firstDocument, firstTenant, 1, "Rare retention clause in the agreement.");
        lexicalMatch.setEmbedding(embeddingWithValue(0.5f));
        chunkRepository.saveAndFlush(lexicalMatch);

        DocumentChunk otherTenantMatch = new DocumentChunk(
            secondDocument, secondTenant, 0, "Rare retention clause belongs to another tenant.");
        otherTenantMatch.setEmbedding(embeddingWithValue(0.0f));
        chunkRepository.saveAndFlush(otherTenantMatch);

        assertThat(chunkRepository.searchHybrid(
            "rare retention clause", queryEmbedding, firstTenant.getId(), 10, 1))
            .extracting(DocumentChunk::getContent)
            .containsExactly("Rare retention clause in the agreement.");
        assertThat(chunkRepository.searchHybridInDocuments(
            "rare retention clause", queryEmbedding, firstTenant.getId(),
            java.util.List.of(firstDocument.getId()), 10, 1))
            .extracting(DocumentChunk::getContent)
            .containsExactly("Rare retention clause in the agreement.");
    }

    private static float[] embeddingWithValue(float value) {
        float[] embedding = new float[768];
        embedding[0] = value;
        return embedding;
    }
}
