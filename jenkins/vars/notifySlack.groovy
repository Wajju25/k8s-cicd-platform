#!/usr/bin/env groovy

import org.cicd.PipelineUtils

/**
 * Send a build notification to Slack. Requires the Slack Notification
 * plugin configured with a bot token credential.
 *
 * Usage:
 *   notifySlack()                                   // status from currentBuild
 *   notifySlack(status: 'PENDING', message: '...')  // explicit
 *
 * Notification failures are logged but never fail the build.
 */
def call(Map config = [:]) {
    String status  = config.get('status', currentBuild.currentResult ?: 'SUCCESS')
    String channel = config.get('channel', '#platform-deploys')
    String message = config.get(
        'message',
        "${env.JOB_NAME} #${env.BUILD_NUMBER} — ${status.toLowerCase()} (<${env.BUILD_URL}|open build>)",
    )

    try {
        slackSend(
            channel: channel,
            color: PipelineUtils.colorFor(status),
            message: message,
        )
    } catch (Exception err) {
        echo "notifySlack: failed to send notification — ${err.message}"
    }
}
