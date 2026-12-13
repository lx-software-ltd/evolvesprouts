import * as fs from "node:fs";
import * as path from "node:path";
import * as cdk from "aws-cdk-lib";
import { Template } from "aws-cdk-lib/assertions";

import { ApiStack } from "../lib/api-stack";

const SUBJECT =
  "repo:lx-software-ltd@321652495/evolvesprouts@1154094921:environment:mail-preview";
const OIDC_HOST = "token.actions.githubusercontent.com";

function ensureBundleStub(): void {
  const dir = path.join(__dirname, "..", "..", ".lambda-build", "base");
  fs.mkdirSync(dir, { recursive: true });
  const marker = fs.openSync(path.join(dir, ".keep"), "a");
  fs.closeSync(marker);
}

function main(): void {
  ensureBundleStub();
  const app = new cdk.App();
  const stack = new ApiStack(app, "TestApi", {
    env: { account: "111111111111", region: "ap-southeast-1" },
  });
  const template = Template.fromStack(stack);
  const resourceCount = Object.keys(template.toJSON().Resources ?? {}).length;
  console.log(`API stack resource count: ${resourceCount}`);
  const policies = template.findResources("AWS::IAM::Policy");
  const preview = Object.values(policies).filter((resource) => {
    const text = JSON.stringify(resource);
    return text.includes("EvolveSproutsMailPreviewRole");
  });
  if (preview.length !== 1) {
    throw new Error(`expected one preview policy, found ${preview.length}`);
  }
  const statements = (
    preview[0].Properties as {
      PolicyDocument: { Statement: Array<Record<string, unknown>> };
    }
  ).PolicyDocument.Statement;
  const sends = statements.filter((statement) => {
    const actions = statement.Action;
    const list = Array.isArray(actions) ? actions : [actions];
    return list.includes("ses:SendRawEmail");
  });
  if (sends.length !== 1) {
    throw new Error(`expected one send statement, found ${sends.length}`);
  }
  const send = sends[0];
  const resource = send.Resource;
  const resources = Array.isArray(resource) ? resource : [resource];
  if (JSON.stringify(resources) !== JSON.stringify(["*"])) {
    throw new Error(`preview resource is ${JSON.stringify(send.Resource)}`);
  }
  const condition = send.Condition as {
    StringEquals: { "ses:FromAddress": unknown };
    "ForAllValues:StringEquals": { "ses:Recipients": unknown };
    Null: { "ses:Recipients": string };
  };
  const from = JSON.stringify(condition.StringEquals["ses:FromAddress"]);
  if (!from.includes("SesSenderEmail") || !from.includes("AuthEmailFromAddress")) {
    throw new Error(`preview From is ${from}`);
  }
  const recipients = condition["ForAllValues:StringEquals"]["ses:Recipients"];
  if (JSON.stringify(recipients) !== JSON.stringify([{ Ref: "MailPreviewTo" }])) {
    throw new Error(`preview recipients are ${JSON.stringify(recipients)}`);
  }
  if (condition.Null["ses:Recipients"] !== "false") {
    throw new Error(`preview Null is ${JSON.stringify(condition.Null)}`);
  }
  const roles = template.findResources("AWS::IAM::Role");
  const roleEntry = Object.entries(roles).find(
    ([, resource]) =>
      (resource.Properties as { RoleName?: string }).RoleName ===
      "EvolveSproutsMailPreviewRole",
  );
  if (!roleEntry) {
    throw new Error("preview role is missing");
  }
  const [roleId, role] = roleEntry;
  const roleProperties = role.Properties as {
    ManagedPolicyArns?: unknown;
    Policies?: unknown;
    AssumeRolePolicyDocument: {
      Statement: Array<{
        Condition?: {
          StringEquals?: Record<string, unknown>;
          StringLike?: unknown;
        };
      }>;
    };
  };
  if (roleProperties.ManagedPolicyArns !== undefined || roleProperties.Policies !== undefined) {
    throw new Error("preview role has a policy besides the send policy");
  }
  const trustStatements = roleProperties.AssumeRolePolicyDocument.Statement;
  if (trustStatements.length !== 1) {
    throw new Error(`preview trust has ${trustStatements.length} statements`);
  }
  const trustCondition = trustStatements[0].Condition;
  const trustEquals = trustCondition?.StringEquals;
  if (
    !trustEquals ||
    trustCondition.StringLike !== undefined ||
    Object.keys(trustEquals).length !== 2 ||
    trustEquals[`${OIDC_HOST}:aud`] !== "sts.amazonaws.com" ||
    trustEquals[`${OIDC_HOST}:sub`] !== SUBJECT
  ) {
    throw new Error(`preview trust is ${JSON.stringify(trustCondition)}`);
  }
  const attached = Object.values(policies).filter((resource) => {
    const attachedRoles = (resource.Properties as { Roles?: unknown }).Roles;
    return JSON.stringify(attachedRoles).includes(`"${roleId}"`);
  });
  if (attached.length !== 1 || attached[0] !== preview[0]) {
    throw new Error(`preview role has ${attached.length} attached policies`);
  }
  if (statements.length !== 1) {
    throw new Error(`preview policy has ${statements.length} statements`);
  }
  const parameters = template.toJSON().Parameters as Record<
    string,
    { NoEcho?: boolean; Default?: string }
  >;
  if (parameters.MailPreviewTo?.NoEcho !== true || parameters.MailPreviewTo?.Default !== "") {
    throw new Error(`MailPreviewTo is ${JSON.stringify(parameters.MailPreviewTo)}`);
  }
  const params = fs.readFileSync(path.join(__dirname, "..", "params", "production.json"), "utf8");
  if (!params.includes("<FROM_GITHUB_SECRET: CDK_PARAM_MAIL_PREVIEW_TO>")) {
    throw new Error("production.json is missing the preview inbox placeholder");
  }
  console.log("Evolve Sprouts mail preview role sends only to MailPreviewTo.");
}

try {
  main();
} catch (err) {
  console.error(err instanceof Error ? err.message : String(err));
  process.exit(1);
}
