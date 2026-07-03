#!/usr/bin/env groovy

import org.cicd.PipelineUtils

/**
 * Build a Docker image and push it to Amazon ECR.
 *
 * Usage:
 *   buildAndPush(
 *       registry:   '123456789012.dkr.ecr.us-east-1.amazonaws.com',
 *       repository: 'orders-api',
 *       tag:        'ab12cd3',
 *       region:     'us-east-1',            // optional, default us-east-1
 *       dockerfile: 'app/Dockerfile',       // optional, default Dockerfile
 *       context:    '.',                    // optional, default .
 *       buildArgs:  [GIT_SHA: 'abc...'],    // optional
 *       build:      true,                   // optional — set false to push a previously built image
 *       push:       true,                   // optional — set false to build without pushing
 *   )
 *
 * Returns the fully qualified image URI.
 */
def call(Map config = [:]) {
    ['registry', 'repository', 'tag'].each { key ->
        if (!config[key]) {
            error "buildAndPush: missing required parameter '${key}'"
        }
    }

    String region     = config.get('region', 'us-east-1')
    String dockerfile = config.get('dockerfile', 'Dockerfile')
    String context    = config.get('context', '.')
    boolean build     = config.get('build', true)
    boolean push      = config.get('push', true)
    Map buildArgs     = config.get('buildArgs', [:])
    String imageUri   = PipelineUtils.imageUri(config.registry, config.repository, config.tag)

    if (build) {
        String buildArgFlags = buildArgs
            .collect { key, value -> "--build-arg ${key}=${value}" }
            .join(' ')

        sh label: "Build ${imageUri}", script: """
            docker build \
                --file ${dockerfile} \
                --tag ${imageUri} \
                ${buildArgFlags} \
                ${context}
        """.stripIndent().trim()
    }

    if (push) {
        sh label: 'Log in to Amazon ECR', script: """
            aws ecr get-login-password --region ${region} \
                | docker login --username AWS --password-stdin ${config.registry}
        """.stripIndent().trim()

        sh label: "Push ${imageUri}", script: "docker push ${imageUri}"
    }

    return imageUri
}
