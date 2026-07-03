package org.cicd

/**
 * Small, side-effect-free helpers shared across pipeline steps.
 * Keeping pure logic here makes the vars/ steps thin and unit-testable
 * with JenkinsPipelineUnit.
 */
class PipelineUtils implements Serializable {

    private static final long serialVersionUID = 1L

    /** Short (7-character) form of a git commit SHA. */
    static String shortSha(String sha) {
        if (!sha) {
            throw new IllegalArgumentException('shortSha: commit SHA is required')
        }
        return sha.take(7)
    }

    /** Fully qualified image URI, e.g. 123456789012.dkr.ecr.us-east-1.amazonaws.com/orders-api:ab12cd3 */
    static String imageUri(String registry, String repository, String tag) {
        return "${registry}/${repository}:${tag}"
    }

    /** Branch name normalized for use in image tags and Kubernetes labels. */
    static String sanitizeBranch(String branch) {
        return branch?.toLowerCase()?.replaceAll(/[^a-z0-9._-]/, '-')
    }

    /** Slack attachment color for a build status. */
    static String colorFor(String status) {
        switch (status?.toUpperCase()) {
            case 'SUCCESS':  return 'good'
            case 'UNSTABLE': return 'warning'
            case 'PENDING':  return '#439FE0'
            default:         return 'danger'
        }
    }
}
