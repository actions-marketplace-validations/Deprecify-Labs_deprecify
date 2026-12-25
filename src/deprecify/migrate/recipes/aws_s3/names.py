"""AWS SDK for Java 1.x -> 2.x, for S3: classes, calls, getters, and the notes.

Sources: AWS's migration guide (docs.aws.amazon.com/sdk-for-java/latest/developer-guide/
migration.html) and its S3 differences page; v2's S3Client, Region and credentials classes.
"""

from __future__ import annotations

V2 = "software.amazon.awssdk"
VERSION = "2.61.0"  # the latest 2.x on Maven Central on 15 Dec 2026

# v1 class -> its v2 class (simple name, import)
CLASSES = {
    "com.amazonaws.services.s3.AmazonS3": ("S3Client", f"{V2}.services.s3.S3Client"),
    "com.amazonaws.services.s3.AmazonS3Client": ("S3Client", f"{V2}.services.s3.S3Client"),
    "com.amazonaws.services.s3.AmazonS3ClientBuilder": ("S3Client", f"{V2}.services.s3.S3Client"),
    "com.amazonaws.regions.Regions": ("Region", f"{V2}.regions.Region"),
    "com.amazonaws.auth.AWSStaticCredentialsProvider": (
        "StaticCredentialsProvider", f"{V2}.auth.credentials.StaticCredentialsProvider"),
    "com.amazonaws.auth.BasicAWSCredentials": (
        "AwsBasicCredentials", f"{V2}.auth.credentials.AwsBasicCredentials"),
    "com.amazonaws.auth.DefaultAWSCredentialsProviderChain": (
        "DefaultCredentialsProvider", f"{V2}.auth.credentials.DefaultCredentialsProvider"),
    "com.amazonaws.auth.EnvironmentVariableCredentialsProvider": (
        "EnvironmentVariableCredentialsProvider",
        f"{V2}.auth.credentials.EnvironmentVariableCredentialsProvider"),
    "com.amazonaws.auth.profile.ProfileCredentialsProvider": (
        "ProfileCredentialsProvider", f"{V2}.auth.credentials.ProfileCredentialsProvider"),
    "com.amazonaws.AmazonServiceException": (
        "AwsServiceException", f"{V2}.awscore.exception.AwsServiceException"),
    "com.amazonaws.services.s3.model.AmazonS3Exception": (
        "S3Exception", f"{V2}.services.s3.model.S3Exception"),
    "com.amazonaws.SdkClientException": (
        "SdkClientException", f"{V2}.core.exception.SdkClientException"),
    "com.amazonaws.AmazonClientException": ("SdkException", f"{V2}.core.exception.SdkException"),
    "com.amazonaws.services.s3.model.S3ObjectSummary": (
        "S3Object", f"{V2}.services.s3.model.S3Object"),
    "com.amazonaws.services.s3.model.Bucket": ("Bucket", f"{V2}.services.s3.model.Bucket"),
}  # fmt: skip
IMPORTS = dict(CLASSES.values())  # 2.x name -> its import
REQUEST_BODY = f"{V2}.core.sync.RequestBody"
URI = "java.net.URI"

# v1 S3 method -> (v2 method, the request builder's setters for v1's positional arguments,
# what to add after the call). Each v1 call is fixed at that many arguments.
CALLS = {
    "getObjectAsString": ("getObjectAsBytes", ("bucket", "key"), ".asUtf8String()"),
    "deleteObject": ("deleteObject", ("bucket", "key"), ""),
    "createBucket": ("createBucket", ("bucket",), ""),
    "deleteBucket": ("deleteBucket", ("bucket",), ""),
    "copyObject": (
        "copyObject",
        ("sourceBucket", "sourceKey", "destinationBucket", "destinationKey"),
        "",
    ),
}
LISTINGS = {  # v1 call + its getter -> v2
    ("listObjectsV2", "getObjectSummaries"): "contents",
    ("listObjects", "getObjectSummaries"): "contents",
}
GETTERS = {  # v1 type -> v1 getter -> v2 accessor, for the values those calls give
    "S3ObjectSummary": {"getKey": "key()", "getSize": "size()", "getETag": "eTag()"},
    "Bucket": {"getName": "name()"},
    "AmazonServiceException": {
        "getStatusCode": "statusCode()",
        "getErrorCode": "awsErrorDetails().errorCode()",
        "getErrorMessage": "awsErrorDetails().errorMessage()",
        "getServiceName": "awsErrorDetails().serviceName()",
        "getRequestId": "requestId()",
        "getMessage": "getMessage()",
    },
}
GETTERS["AmazonS3Exception"] = GETTERS["AmazonServiceException"]
GETTERS["SdkClientException"] = GETTERS["AmazonClientException"] = {"getMessage": "getMessage()"}

WHOLE_NOTE = (
    "Not changed: this file stays on 1.x as a whole until the part above is moved by hand, so "
    "it isn't left half migrated. AWS's migration tool and guide cover more of S3: "
    "https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/migration-tool.html"
)
UNSUPPORTED = "Not changed: {code} has no rewrite here yet"
