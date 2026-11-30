package com.findoc.config;

import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.fail;

class DockerComposeConfigurationTest {
    @Test
    void rootComposeFilePassesDockerComposeConfigValidation() throws IOException, InterruptedException {
        Path repositoryRoot = Path.of("..").toAbsolutePath().normalize();
        Process process = new ProcessBuilder(
            "docker", "compose", "-f", "docker-compose.yml", "config", "--quiet", "--no-env-resolution")
            .directory(repositoryRoot.toFile())
            .redirectErrorStream(true)
            .start();

        if (!process.waitFor(30, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            fail("Docker Compose config validation timed out");
        }

        String output = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        assertThat(process.exitValue())
            .withFailMessage("Docker Compose config validation failed:%n%s", output)
            .isZero();
    }
}
