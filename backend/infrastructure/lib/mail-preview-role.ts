import * as cdk from "aws-cdk-lib";
import * as iam from "aws-cdk-lib/aws-iam";

/**
 * GitHub OIDC subject this repository issues for the mail-preview
 * environment. The organisation uses immutable subjects, so the claim
 * is the ID form. The organisation id and the repository id are public
 * through the GitHub API.
 */
const MAIL_PREVIEW_SUBJECT =
  "repo:lx-software-ltd@321652495/evolvesprouts@1154094921:environment:mail-preview";

const GITHUB_OIDC_HOST = "token.actions.githubusercontent.com";

/**
 * Send-only role for the mail-preview workflow.
 *
 * SES authorizes a raw send against the mailbox identity, and a display
 * name is a different identity, so an identity-ARN resource list denies
 * the call. The grant is `Resource: *` with conditions on the sender
 * and the recipient.
 *
 * `ForAllValues` matches a request that omits `ses:Recipients`. `Null`
 * false makes that key required, so a request with no recipient fails.
 *
 * The From addresses are the customer sender (`hello@`) and the notice
 * sender (`no-reply@`). The preview workflow lists `hello@`, which is
 * the From on every customer preview. If a preview uses an address this
 * list does not contain, SES denies the send.
 */
export function defineMailPreviewRole(
  scope: cdk.Stack,
  input: {
    readonly mailPreviewTo: cdk.CfnParameter;
    readonly sesSenderEmail: cdk.CfnParameter;
    readonly authEmailFromAddress: cdk.CfnParameter;
  },
): iam.Role {
  const providerArn = cdk.Stack.of(scope).formatArn({
    service: "iam",
    region: "",
    resource: "oidc-provider",
    resourceName: GITHUB_OIDC_HOST,
  });
  const role = new iam.Role(scope, "EvolveSproutsMailPreviewRole", {
    roleName: "EvolveSproutsMailPreviewRole",
    description:
      "GitHub environment mail-preview. Sends customer previews only to MailPreviewTo.",
    assumedBy: new iam.WebIdentityPrincipal(providerArn, {
      StringEquals: {
        [`${GITHUB_OIDC_HOST}:aud`]: "sts.amazonaws.com",
        [`${GITHUB_OIDC_HOST}:sub`]: MAIL_PREVIEW_SUBJECT,
      },
    }),
  });
  const policy = new iam.Policy(scope, "EvolveSproutsMailPreviewSendPolicy", {
    statements: [
      new iam.PolicyStatement({
        actions: ["ses:SendEmail", "ses:SendRawEmail"],
        resources: ["*"],
        conditions: {
          StringEquals: {
            "ses:FromAddress": [
              input.sesSenderEmail.valueAsString,
              input.authEmailFromAddress.valueAsString,
            ],
          },
          "ForAllValues:StringEquals": {
            "ses:Recipients": [input.mailPreviewTo.valueAsString],
          },
          Null: {
            "ses:Recipients": "false",
          },
        },
      }),
    ],
  });
  policy.attachToRole(role);
  new cdk.CfnOutput(scope, "MailPreviewRoleName", {
    value: role.roleName,
    description:
      "Set the GitHub variable MAIL_PREVIEW_ROLE_NAME to this name after the mail-preview environment exists.",
  });
  return role;
}
