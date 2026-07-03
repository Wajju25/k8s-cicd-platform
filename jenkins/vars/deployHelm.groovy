#!/usr/bin/env groovy

/**
 * Deploy a Helm release to an EKS cluster.
 *
 * Usage:
 *   deployHelm(
 *       release:    'orders-api',
 *       chart:      'charts/microservice',
 *       namespace:  'orders-dev',
 *       cluster:    'platform-nonprod',
 *       region:     'us-east-1',                          // optional, default us-east-1
 *       valuesFile: 'charts/microservice/values-dev.yaml', // optional
 *       set:        ['image.tag': 'ab12cd3'],              // optional
 *       timeout:    '5m',                                  // optional
 *   )
 *
 * --atomic rolls the release back automatically if the rollout does not
 * become healthy within the timeout, so a failed deploy never leaves the
 * environment in a broken state.
 */
def call(Map config = [:]) {
    ['release', 'chart', 'namespace', 'cluster'].each { key ->
        if (!config[key]) {
            error "deployHelm: missing required parameter '${key}'"
        }
    }

    String region  = config.get('region', 'us-east-1')
    String timeout = config.get('timeout', '5m')
    Map setValues  = config.get('set', [:])

    String valuesFlag = config.valuesFile ? "--values ${config.valuesFile}" : ''
    String setFlags   = setValues
        .collect { key, value -> "--set ${key}=${value}" }
        .join(' ')

    sh label: "Target cluster ${config.cluster}", script: """
        aws eks update-kubeconfig --name ${config.cluster} --region ${region}
    """.stripIndent().trim()

    sh label: "Deploy ${config.release} to ${config.namespace}", script: """
        helm upgrade --install ${config.release} ${config.chart} \
            --namespace ${config.namespace} \
            --create-namespace \
            ${valuesFlag} \
            ${setFlags} \
            --atomic \
            --wait \
            --timeout ${timeout} \
            --history-max 10
    """.stripIndent().trim()

    sh label: 'Record release status', script: """
        helm status ${config.release} --namespace ${config.namespace}
    """.stripIndent().trim()
}
